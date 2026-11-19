import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
<<<<<<< HEAD
import 'baseDatos.dart'; // Importamos el archivo de la base de datos convertido anteriormente

import 'dart:io';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  if (Platform.isLinux || Platform.isWindows) {
    sqfliteFfiInit();
    databaseFactory = databaseFactoryFfi;
  }

  await BaseDatosHelper().inicializarDb();
  runApp(const AveriaApp());
}

// Clase para simular el diccionario "sesion" del código original
class Sesion {
  static int idActual = 0;
  static String nombreActual = "Mecánico";
=======
import 'baseDatos.dart'; // Acceso a la base de datos a través del servidor

void main() {
  runApp(const AveriaApp());
}

// Datos de la sesión abierta (los devuelve el servidor al iniciar sesión)
class Sesion {
  static int idActual = 0;
  static String nombreActual = "Mecánico";
  static String emailActual = "";
  static String? token;

  static void cerrar() {
    idActual = 0;
    nombreActual = "Mecánico";
    emailActual = "";
    token = null;
  }
>>>>>>> origin/main
}

class AveriaApp extends StatefulWidget {
  const AveriaApp({super.key});

  @override
  State<AveriaApp> createState() => _AveriaAppState();
}

class _AveriaAppState extends State<AveriaApp> {
  ThemeMode _themeMode = ThemeMode.dark; // Por defecto oscuro[cite: 3]
  Color _seedColor = Colors.blue; // Por defecto azul[cite: 3]

  void cambiarTema(bool isDark) {
    setState(() {
      _themeMode = isDark ? ThemeMode.dark : ThemeMode.light;
    });
  }

  void cambiarColor(Color color) {
    setState(() {
      _seedColor = color;
    });
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'AverIA',
      themeMode: _themeMode,
      theme: ThemeData(
        colorSchemeSeed: _seedColor,
        brightness: Brightness.light,
        useMaterial3: true,
      ),
      darkTheme: ThemeData(
        colorSchemeSeed: _seedColor,
        brightness: Brightness.dark,
        useMaterial3: true,
      ),
      initialRoute: '/',
      routes: {
        '/': (context) => const LoginScreen(),
        '/registro': (context) => const RegistroScreen(),
        '/chat': (context) => const ChatScreen(),
        '/ajustes': (context) => AjustesScreen(
              cambiarTema: cambiarTema,
              cambiarColor: cambiarColor,
            ),
      },
    );
  }
}

// ==========================================
// WIDGETS REUTILIZABLES (Equivalentes a las funciones Python)
// ==========================================

// Equivalente a paleta(es_oscuro) y fondo_degradado()[cite: 3]
class FondoDegradado extends StatelessWidget {
  final Widget child;
  const FondoDegradado({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final colores = isDark
        ? [Colors.black, Colors.blue.shade900]
        : [Colors.blue.shade100, Colors.blue.shade300];

    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: colores,
        ),
      ),
      child: child,
    );
  }
}

// Equivalente a boton_degradado()[cite: 3]
class BotonDegradado extends StatelessWidget {
  final String texto;
  final VoidCallback onPressed;

  const BotonDegradado({super.key, required this.texto, required this.onPressed});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 300,
      height: 50,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(15),
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Colors.blue.shade400, Colors.purple.shade500],
        ),
      ),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          borderRadius: BorderRadius.circular(15),
          onTap: onPressed,
          child: Center(
            child: Text(
              texto,
              style: const TextStyle(
                fontWeight: FontWeight.bold,
                color: Colors.white,
                fontSize: 16,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

// Equivalente a campo()[cite: 3]
class CampoTextoCustom extends StatelessWidget {
  final String label;
  final bool isPassword;
  final TextEditingController controller;
<<<<<<< HEAD
=======
  final TextInputType? teclado;
>>>>>>> origin/main

  const CampoTextoCustom({
    super.key,
    required this.label,
    this.isPassword = false,
    required this.controller,
<<<<<<< HEAD
=======
    this.teclado,
>>>>>>> origin/main
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 300,
      child: TextField(
        controller: controller,
        obscureText: isPassword,
<<<<<<< HEAD
=======
        keyboardType: teclado,
>>>>>>> origin/main
        decoration: InputDecoration(
          labelText: label,
          filled: true,
          fillColor: Theme.of(context).brightness == Brightness.dark
              ? Colors.blueGrey.shade900
              : Colors.white,
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(15),
            borderSide: BorderSide.none,
          ),
        ),
      ),
    );
  }
}

// ==========================================
// PANTALLAS (Vistas)
// ==========================================

// Equivalente a crear_vista_login()[cite: 3]
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
<<<<<<< HEAD
  final _usuarioController = TextEditingController();
  final _passwordController = TextEditingController();

  void _procesarLogin() async {
    final usuario = _usuarioController.text;
    final password = _passwordController.text;

    if (usuario.isEmpty || password.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text("Introduce usuario y contraseña")),
      );
      return;
    }

    final datosUsuario = await BaseDatosHelper().verificarCredenciales(usuario, password);

    if (datosUsuario != null) {
      Sesion.idActual = datosUsuario['id'];
      Sesion.nombreActual = datosUsuario['nombre'];
      await BaseDatosHelper().registrarIntentoLogin(usuario, "EXITO");
      if (mounted) Navigator.pushReplacementNamed(context, '/chat');
    } else {
      await BaseDatosHelper().registrarIntentoLogin(usuario, "FALLO_CONTRASENA");
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text("Usuario o contraseña incorrectos")),
        );
      }
=======
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  bool _cargando = false;

  void _aviso(String texto) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(texto)));
  }

  void _procesarLogin() async {
    final email = _emailController.text.trim();
    final password = _passwordController.text;

    if (email.isEmpty || password.isEmpty) {
      _aviso("Introduce email y contraseña");
      return;
    }

    setState(() => _cargando = true);
    try {
      final datos = await BaseDatos.iniciarSesion(email, password);
      final usuario = datos['usuario'] as Map<String, dynamic>;
      Sesion.token = datos['token'] as String;
      Sesion.idActual = usuario['id'] as int;
      Sesion.nombreActual = usuario['nombre'] as String;
      Sesion.emailActual = usuario['email'] as String;
      if (mounted) Navigator.pushReplacementNamed(context, '/chat');
    } on ErrorServidor catch (e) {
      if (mounted) _aviso(e.mensaje);
    } finally {
      if (mounted) setState(() => _cargando = false);
>>>>>>> origin/main
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: FondoDegradado(
        child: Center(
          child: SingleChildScrollView(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(Icons.engineering, size: 80, color: Colors.blue.shade400),
                const Text("AverIA", style: TextStyle(fontSize: 36, fontWeight: FontWeight.bold)),
                const SizedBox(height: 20),
<<<<<<< HEAD
                CampoTextoCustom(label: "Usuario", controller: _usuarioController),
                const SizedBox(height: 10),
                CampoTextoCustom(label: "Contraseña", isPassword: true, controller: _passwordController),
                const SizedBox(height: 20),
                BotonDegradado(texto: "Iniciar Sesión", onPressed: _procesarLogin),
=======
                CampoTextoCustom(label: "Email", controller: _emailController, teclado: TextInputType.emailAddress),
                const SizedBox(height: 10),
                CampoTextoCustom(label: "Contraseña", isPassword: true, controller: _passwordController),
                const SizedBox(height: 20),
                BotonDegradado(
                  texto: _cargando ? "Entrando..." : "Iniciar Sesión",
                  onPressed: _cargando ? () {} : _procesarLogin,
                ),
>>>>>>> origin/main
                TextButton(
                  onPressed: () => Navigator.pushNamed(context, '/registro'),
                  child: const Text("¿No tienes cuenta? Regístrate"),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

// Equivalente a crear_vista_registro()[cite: 3]
class RegistroScreen extends StatefulWidget {
  const RegistroScreen({super.key});

  @override
  State<RegistroScreen> createState() => _RegistroScreenState();
}

class _RegistroScreenState extends State<RegistroScreen> {
<<<<<<< HEAD
  final _nombreController = TextEditingController();
  final _usuarioController = TextEditingController();
  final _passController = TextEditingController();
  final _repPassController = TextEditingController();

  void _procesarRegistro() async {
    final nombre = _nombreController.text;
    final usuario = _usuarioController.text;
    final password = _passController.text;
    final repPassword = _repPassController.text;

    if (nombre.isEmpty || usuario.isEmpty || password.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text("Rellena todos los campos")));
      return;
    }
    if (password != repPassword) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text("Las contraseñas no coinciden")));
      return;
    }

    bool exito = await BaseDatosHelper().registrarUsuarioDb(nombre, usuario, password);
    if (exito) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text("¡Cuenta creada! Ya puedes iniciar sesión.")));
        Navigator.pop(context);
      }
    } else {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text("El nombre de usuario ya existe")));
      }
=======
  static const int minimoPassword = 5;
  static final RegExp formatoEmail = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  final _nombreController = TextEditingController();
  final _emailController = TextEditingController();
  final _passController = TextEditingController();
  final _repPassController = TextEditingController();
  bool _cargando = false;

  void _aviso(String texto) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(texto)));
  }

  void _procesarRegistro() async {
    final nombre = _nombreController.text.trim();
    final email = _emailController.text.trim();
    final password = _passController.text;
    final repPassword = _repPassController.text;

    if (nombre.isEmpty || email.isEmpty || password.isEmpty) {
      _aviso("Rellena todos los campos");
      return;
    }
    if (!formatoEmail.hasMatch(email)) {
      _aviso("El email no es válido");
      return;
    }
    if (password.length < minimoPassword) {
      _aviso("La contraseña debe tener al menos $minimoPassword caracteres");
      return;
    }
    if (password != repPassword) {
      _aviso("Las contraseñas no coinciden");
      return;
    }

    setState(() => _cargando = true);
    try {
      await BaseDatos.registrar(nombre, email, password);
      if (mounted) {
        _aviso("¡Cuenta creada! Ya puedes iniciar sesión.");
        Navigator.pop(context);
      }
    } on ErrorServidor catch (e) {
      if (mounted) _aviso(e.mensaje);
    } finally {
      if (mounted) setState(() => _cargando = false);
>>>>>>> origin/main
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: FondoDegradado(
        child: Center(
          child: SingleChildScrollView(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const SizedBox(height: 30),
                Icon(Icons.person_add, size: 80, color: Colors.blue.shade400),
                const Text("Crear Cuenta", style: TextStyle(fontSize: 32, fontWeight: FontWeight.bold)),
                const SizedBox(height: 10),
                CampoTextoCustom(label: "Nombre completo", controller: _nombreController),
                const SizedBox(height: 10),
<<<<<<< HEAD
                CampoTextoCustom(label: "Usuario", controller: _usuarioController),
=======
                CampoTextoCustom(label: "Email", controller: _emailController, teclado: TextInputType.emailAddress),
>>>>>>> origin/main
                const SizedBox(height: 10),
                CampoTextoCustom(label: "Contraseña", isPassword: true, controller: _passController),
                const SizedBox(height: 10),
                CampoTextoCustom(label: "Repetir Contraseña", isPassword: true, controller: _repPassController),
                const SizedBox(height: 20),
<<<<<<< HEAD
                BotonDegradado(texto: "Registrarse", onPressed: _procesarRegistro),
=======
                BotonDegradado(
                  texto: _cargando ? "Creando cuenta..." : "Registrarse",
                  onPressed: _cargando ? () {} : _procesarRegistro,
                ),
>>>>>>> origin/main
                TextButton(
                  onPressed: () => Navigator.pop(context),
                  child: const Text("Volver al Login"),
                ),
                const SizedBox(height: 30),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

// Equivalente a crear_vista_chat()[cite: 3]
class ChatScreen extends StatelessWidget {
  const ChatScreen({super.key});

  Future<void> _subirDocumento(BuildContext context) async {
    FilePickerResult? result = await FilePicker.platform.pickFiles();
    if (result != null && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text("Archivo seleccionado: ${result.files.single.name}")),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final burbujaColor = isDark ? Colors.blueGrey.shade900 : Colors.white;

    return Scaffold(
      appBar: AppBar(
        title: const Text("AverIA", style: TextStyle(fontWeight: FontWeight.bold)),
        centerTitle: true,
        backgroundColor: isDark ? Colors.black : Colors.blue.shade100,
        actions: [
          IconButton(
            icon: const Icon(Icons.settings),
            onPressed: () => Navigator.pushNamed(context, '/ajustes'),
          )
        ],
      ),
      drawer: Drawer(
        child: ListView(
          padding: EdgeInsets.zero,
          children: const [
            SizedBox(height: 50),
            Padding(
              padding: EdgeInsets.all(16.0),
              child: Text("Historial de Diagnósticos", style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
            ),
            Divider(),
            ListTile(leading: Icon(Icons.build), title: Text("Fallo Motor Audi A4")),
            ListTile(leading: Icon(Icons.directions_car), title: Text("Transmisión BMW")),
            ListTile(leading: Icon(Icons.warning), title: Text("Código OBD2 P0420")),
          ],
        ),
      ),
      body: FondoDegradado(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.all(20),
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(Icons.smart_toy, color: Colors.blue.shade400, size: 30),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Container(
                          padding: const EdgeInsets.all(15),
                          decoration: BoxDecoration(
                            color: burbujaColor,
                            borderRadius: const BorderRadius.only(
                              topLeft: Radius.circular(20),
                              topRight: Radius.circular(20),
                              bottomRight: Radius.circular(20),
                            ),
                          ),
                          child: const Text("¡Hola! Soy tu asistente de taller. Sube una foto del manual, usa el micrófono o escribe un código de error."),
                        ),
                      ),
                    ],
                  )
                ],
              ),
            ),
            Container(
              padding: const EdgeInsets.only(left: 5, top: 5, right: 5, bottom: 10),
              child: Row(
                children: [
                  IconButton(icon: const Icon(Icons.attach_file), onPressed: () => _subirDocumento(context)),
                  IconButton(icon: const Icon(Icons.camera_alt), onPressed: () {}),
                  IconButton(icon: const Icon(Icons.mic), onPressed: () {}),
                  Expanded(
                    child: TextField(
                      decoration: InputDecoration(
                        hintText: "Escribe el código...",
                        filled: true,
                        fillColor: isDark ? Colors.blueGrey.shade900 : Colors.white,
                        contentPadding: const EdgeInsets.all(15),
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(30),
                          borderSide: BorderSide.none,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 5),
                  CircleAvatar(
                    backgroundColor: Colors.blue.shade500,
                    child: IconButton(
                      icon: const Icon(Icons.send, color: Colors.white),
                      onPressed: () {},
                    ),
                  )
                ],
              ),
            )
          ],
        ),
      ),
    );
  }
}

// Equivalente a crear_vista_ajustes()[cite: 3]
class AjustesScreen extends StatelessWidget {
  final Function(bool) cambiarTema;
  final Function(Color) cambiarColor;

  const AjustesScreen({super.key, required this.cambiarTema, required this.cambiarColor});

  Widget _crearBotonColor(Color color, String nombre) {
    return Padding(
      padding: const EdgeInsets.all(4.0),
      child: FilledButton(
        style: FilledButton.styleFrom(backgroundColor: color),
        onPressed: () => cambiarColor(color),
        child: Text(nombre, style: const TextStyle(color: Colors.white)),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Scaffold(
      appBar: AppBar(
        title: const Text("Perfil y Ajustes", style: TextStyle(fontWeight: FontWeight.bold)),
      ),
      body: Padding(
        padding: const EdgeInsets.all(20.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            ListTile(
              leading: const CircleAvatar(radius: 30, child: Icon(Icons.person)),
              title: Text(Sesion.nombreActual, style: const TextStyle(fontWeight: FontWeight.bold)),
<<<<<<< HEAD
              subtitle: Text("ID: TALLER-${Sesion.idActual.toString().padLeft(3, '0')}"),
=======
              subtitle: Text("${Sesion.emailActual}\nID: TALLER-${Sesion.idActual.toString().padLeft(3, '0')}"),
>>>>>>> origin/main
            ),
            const Divider(height: 40, thickness: 1),
            Text("Apariencia", style: TextStyle(fontWeight: FontWeight.bold, color: Theme.of(context).primaryColor)),
            SwitchListTile(
              title: const Text("Modo Oscuro"),
              value: isDark,
              onChanged: (val) => cambiarTema(val),
            ),
            const Divider(height: 40, thickness: 1),
            Text("Color Principal", style: TextStyle(fontWeight: FontWeight.bold, color: Theme.of(context).primaryColor)),
            Wrap(
              children: [
                _crearBotonColor(Colors.blue, "Azul"),
                _crearBotonColor(Colors.red, "Rojo"),
                _crearBotonColor(Colors.green, "Verde"),
                _crearBotonColor(Colors.orange, "Naranja"),
              ],
            ),
            const Divider(height: 40, thickness: 1),
            FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: Colors.red),
              onPressed: () {
<<<<<<< HEAD
                Sesion.idActual = 0;
                Sesion.nombreActual = "Mecánico";
=======
                final token = Sesion.token;
                Sesion.cerrar();
                if (token != null) BaseDatos.cerrarSesion(token);
>>>>>>> origin/main
                Navigator.pushNamedAndRemoveUntil(context, '/', (route) => false);
              },
              icon: const Icon(Icons.logout, color: Colors.white),
              label: const Text("Cerrar Sesión", style: TextStyle(color: Colors.white)),
            )
          ],
        ),
      ),
    );
  }
}