import sqlite3
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "sesiones_taller.db")

def inicializar_db():
    """Crea el archivo de la base de datos y las tablas si no existen."""
    conexion = sqlite3.connect(DB_PATH)
    cursor = conexion.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS registro_sesiones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL,
            fecha_hora TEXT NOT NULL,
            estado TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            usuario TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    
    conexion.commit()
    conexion.close()
    print("Base de datos inicializada correctamente.")

def registrar_usuario_db(nombre, usuario, password):
    """Guarda un nuevo usuario. Devuelve True si es exitoso, False si el usuario ya existe."""
    conexion = sqlite3.connect(DB_PATH)
    cursor = conexion.cursor()
    try:
        cursor.execute("INSERT INTO usuarios (nombre, usuario, password) VALUES (?, ?, ?)", (nombre, usuario, password))
        conexion.commit()
        exito = True
    except sqlite3.IntegrityError:
        exito = False 
    conexion.close()
    return exito

def registrar_intento_login(usuario, estado):
    """Guarda un nuevo registro de sesión en la base de datos."""
    conexion = sqlite3.connect(DB_PATH)
    cursor = conexion.cursor()
    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        "INSERT INTO registro_sesiones (usuario, fecha_hora, estado) VALUES (?, ?, ?)",
        (usuario, fecha_actual, estado)
    )
    conexion.commit()
    conexion.close()
    print(f"Registro guardado: {usuario} - {estado} a las {fecha_actual}")

def verificar_credenciales(usuario, password):
    print(f"DEBUG -> Intentando login con Usuario: '{usuario}' y Contraseña: '{password}'")
    
    conexion = sqlite3.connect(DB_PATH)
    cursor = conexion.cursor()
    cursor.execute("SELECT id, nombre, usuario FROM usuarios WHERE usuario = ? AND password = ?", (usuario, password))
    resultado = cursor.fetchone() 
    conexion.close()
    
    print(f"DEBUG -> Resultado de la BD: {resultado}")
    return resultado