import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:http/io_client.dart';

typedef Datos = Map<String, dynamic>;

class ErrorApi implements Exception {
  const ErrorApi(this.codigo, this.mensaje);
  final int codigo;
  final String mensaje;
}

class Sesion {
  const Sesion(this.token, this.usuario);
  final String token;
  final Datos usuario;

  bool get esAdmin => usuario['role'] == 'admin';
}

class AveriaApi {
  const AveriaApi({this.cliente = _cliente, this.destino});

  final http.Client Function() cliente;
  final Uri? destino;
  static const _config = String.fromEnvironment('AVERIA_API_URL');
  static const maxPdf = 20 * 1024 * 1024;

  static http.Client _cliente() =>
      IOClient(HttpClient()..connectionTimeout = const Duration(seconds: 8));

  Uri _url(String ruta) {
    final predeterminada = Platform.isAndroid ? '10.0.2.2' : '127.0.0.1';
    final base =
        destino ??
        Uri.tryParse(_config.isEmpty ? 'http://$predeterminada:8002' : _config);
    if (base == null ||
        base.host.isEmpty ||
        base.userInfo.isNotEmpty ||
        base.hasQuery ||
        base.hasFragment ||
        (base.scheme != 'https' &&
            !(base.scheme == 'http' &&
                (kDebugMode ||
                    base.host == '127.0.0.1' ||
                    base.host == 'localhost')))) {
      throw const ErrorApi(
        0,
        'Configura una URL válida del servidor con HTTPS.',
      );
    }
    return base.replace(
      path: '${base.path.replaceFirst(RegExp(r'/$'), '')}/api$ruta',
    );
  }

  Future<dynamic> _peticion(
    String metodo,
    String ruta, {
    Sesion? sesion,
    Datos? datos,
    File? archivo,
    int segundos = 15,
    bool pdf = false,
  }) async {
    final uri = _url(ruta);
    final http.BaseRequest peticion;
    if (archivo == null) {
      final json = http.Request(metodo, uri);
      if (datos != null) {
        json.headers['Content-Type'] = 'application/json; charset=utf-8';
        json.body = jsonEncode(datos);
      }
      peticion = json;
    } else {
      final subida = http.MultipartRequest(metodo, uri);
      try {
        final nBytes = await archivo.length();
        if (nBytes > maxPdf) {
          throw const ErrorApi(413, 'El PDF no puede superar los 20 MiB.');
        }
        subida.files.add(
          await http.MultipartFile.fromPath('file', archivo.path),
        );
      } on FileSystemException {
        throw const ErrorApi(0, 'No se pudo leer el PDF seleccionado.');
      }
      peticion = subida;
    }
    peticion.followRedirects = false;
    peticion.headers['Accept'] = pdf ? 'application/pdf' : 'application/json';
    if (sesion != null) {
      peticion.headers['Authorization'] = 'Bearer ${sesion.token}';
    }

    final conexion = cliente();
    try {
      final respuesta = await conexion
          .send(peticion)
          .then(http.Response.fromStream)
          .timeout(Duration(seconds: segundos));

      final status = respuesta.statusCode;
      if (pdf && status >= 200 && status < 300) {
        final tipo = respuesta.headers['content-type']?.split(';').first.trim();
        if (tipo?.toLowerCase() != 'application/pdf') {
          throw const ErrorApi(0, 'El servidor no devolvió un PDF.');
        }
        return respuesta.bodyBytes;
      }
      final texto = utf8.decode(respuesta.bodyBytes, allowMalformed: true);
      dynamic json;
      try {
        json = texto.isEmpty ? null : jsonDecode(texto);
      } on FormatException {
        if (status >= 200 && status < 300) {
          throw const ErrorApi(
            0,
            'El servidor devolvió un formato inesperado.',
          );
        }
      }
      if (status < 200 || status >= 300) {
        final detalle = json is Map ? json['detail'] : null;
        throw ErrorApi(
          status,
          detalle is String
              ? detalle
              : (status == 422
                    ? 'Revisa los datos introducidos.'
                    : 'Error del servidor ($status).'),
        );
      }
      return json;
    } on TimeoutException {
      throw const ErrorApi(
        0,
        'El servidor tardó demasiado. Revisa el historial antes de repetir.',
      );
    } on IOException {
      throw const ErrorApi(0, 'No se pudo conectar con el servidor de AverIA.');
    } on http.ClientException {
      throw const ErrorApi(0, 'No se pudo conectar con el servidor de AverIA.');
    } finally {
      conexion.close();
    }
  }

  Future<void> registrar(String nombre, String email, String password) =>
      _peticion(
        'POST',
        '/register',
        datos: {'name': nombre, 'email': email, 'password': password},
      );

  Future<Sesion> entrar(String email, String password) async {
    final Datos datos = await _peticion(
      'POST',
      '/login',
      datos: {'email': email, 'password': password},
    );
    return Sesion(datos['token'] as String, datos['user'] as Datos);
  }

  Future<void> salir(Sesion sesion) =>
      _peticion('POST', '/logout', sesion: sesion);

  Future<List<Datos>> conversaciones(
    Sesion sesion, {
    bool auditoria = false,
  }) async => List<Datos>.from(
    await _peticion(
      'GET',
      auditoria ? '/admin/conversations' : '/conversations',
      sesion: sesion,
    ) as List,
  );

  Future<Datos> crearChat(Sesion sesion, String? version) async =>
      await _peticion(
        'POST',
        '/conversations',
        sesion: sesion,
        datos: {'vehicle_version': version},
      ) as Datos;

  Future<Datos> cambiarChat(Sesion sesion, int id, Datos cambios) async =>
      await _peticion(
        'PATCH',
        '/conversations/$id',
        sesion: sesion,
        datos: cambios,
      ) as Datos;

  Future<void> borrarChat(Sesion sesion, int id) =>
      _peticion('DELETE', '/conversations/$id', sesion: sesion);

  Future<List<Datos>> mensajes(
    Sesion sesion,
    int id, {
    bool auditoria = false,
  }) async => List<Datos>.from(
    await _peticion(
      'GET',
      '${auditoria ? '/admin' : ''}/conversations/$id/messages',
      sesion: sesion,
    ) as List,
  );

  Future<Datos> preguntar(Sesion sesion, int id, String pregunta) async =>
      await _peticion(
        'POST',
        '/conversations/$id/messages',
        sesion: sesion,
        datos: {'content': pregunta},
        segundos: 90,
      ) as Datos;

  Future<Uint8List> pdfFuente(
    Sesion sesion,
    int conversacion,
    int mensaje,
    int posicion,
  ) async => await _peticion(
    'GET',
    '/conversations/$conversacion/messages/$mensaje/sources/$posicion/pdf',
    sesion: sesion,
    segundos: 60,
    pdf: true,
  ) as Uint8List;

  Future<void> feedback(Sesion sesion, int id, bool util) => _peticion(
    'PUT',
    '/messages/$id/feedback',
    sesion: sesion,
    datos: {'is_useful': util},
  );

  Future<List<Datos>> documentos(Sesion sesion) async => List<Datos>.from(
    await _peticion('GET', '/admin/documents', sesion: sesion) as List,
  );

  Future<Uint8List> pdfGestionado(Sesion sesion, String id) async =>
      await _peticion(
        'GET',
        '/admin/documents/${Uri.encodeComponent(id)}/pdf',
        sesion: sesion,
        segundos: 60,
        pdf: true,
      ) as Uint8List;

  Future<void> guardarPdf(Sesion sesion, File archivo, [String? id]) =>
      _peticion(
        id == null ? 'POST' : 'PUT',
        id == null
            ? '/admin/documents'
            : '/admin/documents/${Uri.encodeComponent(id)}',
        sesion: sesion,
        archivo: archivo,
        segundos: 180,
      );

  Future<void> borrarPdf(Sesion sesion, String id) => _peticion(
    'DELETE',
    '/admin/documents/${Uri.encodeComponent(id)}',
    sesion: sesion,
  );
}
