import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'baseDatos.dart'; // Importamos el archivo de la base de datos convertido anteriormente

import 'dart:io';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

void main() async {
  final stopwatch = Stopwatch()..start();
  WidgetsFlutterBinding.ensureInitialized();

  if (Platform.isLinux || Platform.isWindows) {
    sqfliteFfiInit();
    databaseFactory = databaseFactoryFfi;
  }

  await BaseDatosHelper().inicializarDb();
  runApp(const AveriaApp());
  stopwatch.stop();
  debugPrint('[BENCHMARK] Inicialización App + BD: ${stopwatch.elapsedMilliseconds} ms');
}

// Clase para simular el diccionario "sesion" del código original
class Sesion {
  static int idActual = 0;
  static String nombreActual = "Mecánico";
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

  const CampoTextoCustom({
    super.key,
    required this.label,
    this.isPassword = false,
    required this.controller,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 300,
      child: TextField(
        controller: controller,
        obscureText: isPassword,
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
  final _usuarioController = TextEditingController();
  final _passwordController = TextEditingController();

  void _procesarLogin() async {
    final stopwatch = Stopwatch()..start();
    final usuario = _usuarioController.text;
    final password = _passwordController.text;

    if (usuario.isEmpty || password.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text("Introduce usuario y contraseña")),
      );
      return;
      stopwatch.stop();
      debugPrint('[BENCHMARK] Proceso Login completo: ${stopwatch.elapsedMilliseconds} ms');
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
                CampoTextoCustom(label: "Usuario", controller: _usuarioController),
                const SizedBox(height: 10),
                CampoTextoCustom(label: "Contraseña", isPassword: true, controller: _passwordController),
                const SizedBox(height: 20),
                BotonDegradado(texto: "Iniciar Sesión", onPressed: _procesarLogin),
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
                CampoTextoCustom(label: "Usuario", controller: _usuarioController),
                const SizedBox(height: 10),
                CampoTextoCustom(label: "Contraseña", isPassword: true, controller: _passController),
                const SizedBox(height: 10),
                CampoTextoCustom(label: "Repetir Contraseña", isPassword: true, controller: _repPassController),
                const SizedBox(height: 20),
                BotonDegradado(texto: "Registrarse", onPressed: _procesarRegistro),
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
              subtitle: Text("ID: TALLER-${Sesion.idActual.toString().padLeft(3, '0')}"),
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
                Sesion.idActual = 0;
                Sesion.nombreActual = "Mecánico";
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