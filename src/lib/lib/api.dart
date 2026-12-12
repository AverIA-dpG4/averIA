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
  const Sesion(this.token, this.usuario, this.servidor);
  final String token;
  final Datos usuario;
  final Uri servidor;

  bool get esAdmin => usuario['role'] == 'admin';
}

class AveriaApi {
  const AveriaApi({this.cliente = _cliente, this.destino});

  final http.Client Function() cliente;
  final Uri? destino;
  static const _config = String.fromEnvironment('AVERIA_API_URL');
  static const permiteHttpLocal =
      kDebugMode || bool.fromEnvironment('AVERIA_ALLOW_LOCAL_HTTP');
  static const maxPdf = 20 * 1024 * 1024;

  static http.Client _cliente() =>
      IOClient(HttpClient()..connectionTimeout = const Duration(seconds: 8));

  static String get servidorCompilado {
    if (_config.isNotEmpty) return _config;
    final host = Platform.isAndroid ? '10.0.2.2' : '127.0.0.1';
    return 'http://$host:8002';
  }

  AveriaApi enServidor(Uri nuevo) =>
      AveriaApi(cliente: cliente, destino: nuevo);

  Uri get servidor => _validarServidor(
    destino?.toString() ?? servidorCompilado,
    bucleLocalDeEscritorio: destino == null && !Platform.isAndroid,
  );

  static Uri validarServidor(String texto) => _validarServidor(texto);

  static Uri _validarServidor(
    String texto, {
    bool bucleLocalDeEscritorio = false,
  }) {
    const error = ErrorApi(
      0,
      permiteHttpLocal
          ? 'Introduce una URL HTTPS o una URL HTTP de la red local.'
          : 'Introduce una URL válida del servidor con HTTPS.',
    );
    final entrada = texto.trim();
    if (RegExp(r'[\s\\]').hasMatch(entrada)) throw error;
    final base = Uri.tryParse(
      entrada.contains('://') ? entrada : 'https://$entrada',
    );
    if (base == null ||
        base.host.isEmpty ||
        base.authority.contains('@') ||
        base.hasQuery ||
        base.hasFragment ||
        (base.hasPort && (base.port < 1 || base.port > 65535))) {
      throw error;
    }

    final host = base.host;
    final ip = InternetAddress.tryParse(host);
    final dominio = RegExp(
      r'^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)*[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$',
      caseSensitive: false,
    );
    if (ip == null &&
        (host.length > 253 ||
            !dominio.hasMatch(host) ||
            RegExp(r'^[0-9.]+$').hasMatch(host))) {
      throw error;
    }

    final octetos = ip?.type == InternetAddressType.IPv4
        ? ip!.rawAddress
        : null;
    final bucleLocal = host == 'localhost' || ip?.isLoopback == true;
    final privada =
        octetos != null &&
        (octetos[0] == 10 ||
            (octetos[0] == 172 && octetos[1] >= 16 && octetos[1] <= 31) ||
            (octetos[0] == 192 && octetos[1] == 168));
    if (base.scheme != 'https' &&
        !(base.scheme == 'http' &&
            ((permiteHttpLocal && (bucleLocal || privada)) ||
                (bucleLocalDeEscritorio && bucleLocal)))) {
      throw error;
    }
    return base.replace(path: base.path.replaceFirst(RegExp(r'/+$'), ''));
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
    final base = servidor;
    if (sesion != null && sesion.servidor != base) {
      throw const ErrorApi(0, 'Inicia sesión en el servidor actual.');
    }
    final uri = base.replace(path: '${base.path}/api$ruta');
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
    final respuesta = await _peticion(
      'POST',
      '/login',
      datos: {'email': email, 'password': password},
    );
    if (respuesta
        case {'token': final String token, 'user': final Datos usuario}
        when token.isNotEmpty &&
            usuario['name'] is String &&
            usuario['email'] is String &&
            usuario['role'] is String) {
      return Sesion(token, usuario, servidor);
    }
    throw const ErrorApi(
      0,
      'El servidor no devolvió una sesión válida de AverIA. Revisa la URL.',
    );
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
        // Ollama allows a 120-second read; leave time for retrieval too.
        segundos: 135,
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

  Future<void> feedback(
    Sesion sesion,
    int id,
    bool util, {
    String? comentario,
  }) => _peticion(
    'PUT',
    '/messages/$id/feedback',
    sesion: sesion,
    datos: {'is_useful': util, 'comment': comentario},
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
