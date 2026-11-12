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