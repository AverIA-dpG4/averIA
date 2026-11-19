<<<<<<< HEAD
import 'package:sqflite/sqflite.dart';
import 'dart:async';
import 'package:path/path.dart';

class BaseDatosHelper {
  static final BaseDatosHelper _instance = BaseDatosHelper._internal();
  static Database? _database;

  factory BaseDatosHelper() {
    return _instance;
  }

  BaseDatosHelper._internal();

  Future<Database> get database async {
    if (_database != null) return _database!;
    _database = await inicializarDb();
    return _database!;
  }

  Future<Database> inicializarDb() async {
    String path = join(await getDatabasesPath(), 'averia.db');
    
    return await openDatabase(
      path,
      version: 1,
      onCreate: (Database db, int version) async {
        await db.execute('''
          CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            nombre TEXT, 
            usuario TEXT UNIQUE, 
            password TEXT
          )
        ''');
        await db.execute('''
          CREATE TABLE IF NOT EXISTS logins (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            usuario TEXT, 
            estado TEXT, 
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP
          )
        ''');
      },
    );
  }

 Future<Map<String, dynamic>?> verificarCredenciales(String usuario, String password) async {
  final db = await database;
  List<Map<String, dynamic>> result = await db.query(
    'usuarios',
    columns: ['id', 'nombre', 'usuario'],
    where: 'usuario = ? AND password = ?',
    whereArgs: [usuario, password],
  );

  if (result.isNotEmpty) {
    return result.first;
  }
  return null;
}

  Future<bool> registrarUsuarioDb(String nombre, String usuario, String password) async {
    final db = await database;
    try {
      await db.insert(
        'usuarios',
        {
          'nombre': nombre,
          'usuario': usuario,
          'password': password,
        },
        conflictAlgorithm: ConflictAlgorithm.fail,
      );
      return true;
    } catch (e) {
      return false;
    }
  }

  Future<void> registrarIntentoLogin(String usuario, String estado) async {
    final db = await database;
    await db.insert(
      'logins',
      {
        'usuario': usuario,
        'estado': estado,
      },
    );
    return null;
  }
}
=======
import 'dart:async';
import 'dart:convert';
import 'dart:io';

/// Acceso a la base de datos de la aplicación (src/database) a través del servidor
/// (src/api_usuarios.py). La app ya no guarda usuarios dentro del móvil.
class BaseDatos {
  /// Dirección del servidor. 10.0.2.2 es el ordenador visto desde el emulador de Android.
  /// En un móvil real hay que poner la IP del ordenador en la red, p. ej. 'http://192.168.1.20:8002'.
  static const String servidor = 'http://10.0.2.2:8002';
  static const Duration _espera = Duration(seconds: 10);

  /// Crea una cuenta. Lanza [ErrorServidor] si los datos no son válidos o el email ya existe.
  static Future<void> registrar(String nombre, String email, String password) async {
    await _peticion('POST', '/api/registro', cuerpo: {
      'nombre': nombre,
      'email': email,
      'password': password,
    });
  }

  /// Inicia sesión. Devuelve {'token': ..., 'usuario': {'id', 'email', 'nombre', 'rol'}}.
  static Future<Map<String, dynamic>> iniciarSesion(String email, String password) {
    return _peticion('POST', '/api/login', cuerpo: {'email': email, 'password': password});
  }

  /// Cierra la sesión en el servidor para que el token deje de valer.
  static Future<void> cerrarSesion(String token) async {
    try {
      await _peticion('POST', '/api/logout', token: token);
    } on ErrorServidor {
      // Si el servidor no responde, la sesión caduca sola a los 7 días.
    }
  }

  static Future<Map<String, dynamic>> _peticion(String metodo, String ruta,
      {Map<String, dynamic>? cuerpo, String? token}) async {
    final cliente = HttpClient()..connectionTimeout = _espera;
    try {
      final peticion = await cliente.openUrl(metodo, Uri.parse('$servidor$ruta')).timeout(_espera);
      peticion.headers.contentType = ContentType.json;
      if (token != null) {
        peticion.headers.set(HttpHeaders.authorizationHeader, 'Bearer $token');
      }
      if (cuerpo != null) {
        peticion.write(jsonEncode(cuerpo));
      }
      final respuesta = await peticion.close().timeout(_espera);
      final texto = await respuesta.transform(utf8.decoder).join();

      dynamic datos;
      try {
        datos = texto.isEmpty ? null : jsonDecode(texto);
      } on FormatException {
        datos = texto;
      }

      if (respuesta.statusCode >= 400) {
        throw ErrorServidor(respuesta.statusCode, _mensajeDeError(respuesta.statusCode, datos));
      }
      return datos is Map<String, dynamic> ? datos : <String, dynamic>{};
    } on SocketException {
      throw ErrorServidor(0, 'No se pudo conectar con el servidor. ¿Está encendido?');
    } on TimeoutException {
      throw ErrorServidor(0, 'El servidor no responde.');
    } on HttpException {
      throw ErrorServidor(0, 'Error de conexión con el servidor.');
    } finally {
      cliente.close();
    }
  }

  static String _mensajeDeError(int codigo, dynamic datos) {
    // FastAPI devuelve {"detail": "mensaje"} en los errores.
    if (datos is Map && datos['detail'] is String) return datos['detail'] as String;
    if (codigo == 422) return 'Los datos no son válidos.';
    if (datos is String && datos.isNotEmpty) return datos;
    return 'Error del servidor ($codigo).';
  }
}

class ErrorServidor implements Exception {
  final int codigo;
  final String mensaje;

  ErrorServidor(this.codigo, this.mensaje);

  @override
  String toString() => mensaje;
}
>>>>>>> origin/main
