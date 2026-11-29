import 'dart:async';

import 'package:flutter/material.dart';

import 'api.dart';
import 'chat.dart';

void main() => runApp(const AveriaApp());

class AveriaApp extends StatefulWidget {
  const AveriaApp({super.key, this.api = const AveriaApi()});
  final AveriaApi api;

  @override
  State<AveriaApp> createState() => _AveriaAppState();
}

class _AveriaAppState extends State<AveriaApp> {
  final _navegador = GlobalKey<NavigatorState>();
  Sesion? _sesion;
  String? _aviso;
  ThemeMode _modo = ThemeMode.system;
  Color _color = const Color(0xFF005BB5);

  void _cerrar({required bool caducada}) {
    final sesion = _sesion;
    if (sesion == null) return;
    _navegador.currentState?.popUntil((ruta) => ruta.isFirst);
    setState(() {
      _sesion = null;
      _aviso = caducada ? 'La sesión ha caducado. Vuelve a entrar.' : null;
    });
    if (!caducada) {
      unawaited(widget.api.salir(sesion).onError<ErrorApi>((_, _) {}));
    }
  }

  void _ajustes(BuildContext context, Sesion sesion) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (context) {
          final tema = Theme.of(context);
          return Scaffold(
            appBar: AppBar(title: const Text('Perfil y ajustes')),
            body: ListView(
              padding: const EdgeInsets.all(20),
              children: [
                ListTile(
                  leading: const CircleAvatar(child: Icon(Icons.person)),
                  title: Text(sesion.usuario['nombre'] as String),
                  subtitle: Text(sesion.usuario['email'] as String),
                ),
                const Divider(),
                SwitchListTile(
                  title: const Text('Modo oscuro'),
                  value: tema.brightness == Brightness.dark,
                  onChanged: (oscuro) => setState(
                    () => _modo = oscuro ? ThemeMode.dark : ThemeMode.light,
                  ),
                ),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final (nombre, color) in const [
                      ('Azul ARSOFT', Color(0xFF005BB5)),
                      ('Azul marino', Color(0xFF0A2463)),
                      ('Cian', Color(0xFF00A8E8)),
                      ('Gris acero', Color(0xFF455A64)),
                    ])
                      ChoiceChip(
                        label: Text(nombre),
                        selected: _color == color,
                        onSelected: (_) {
                          setState(() => _color = color);
                        },
                      ),
                  ],
                ),
                const Divider(height: 40),
                OutlinedButton.icon(
                  onPressed: () => _cerrar(caducada: false),
                  icon: const Icon(Icons.logout),
                  label: const Text('Cerrar sesión'),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  ThemeData _tema(Brightness brillo) => ThemeData(
    colorScheme: ColorScheme.fromSeed(seedColor: _color, brightness: brillo),
    inputDecorationTheme: const InputDecorationTheme(
      border: OutlineInputBorder(),
    ),
  );

  @override
  Widget build(BuildContext context) {
    final sesion = _sesion;
    return MaterialApp(
      title: 'AverIA',
      navigatorKey: _navegador,
      debugShowCheckedModeBanner: false,
      themeMode: _modo,
      theme: _tema(Brightness.light),
      darkTheme: _tema(Brightness.dark),
      home: sesion == null
          ? Acceso(
              api: widget.api,
              aviso: _aviso,
              alEntrar: (sesion) => setState(() => _sesion = sesion),
            )
          : ChatScreen(
              api: widget.api,
              sesion: sesion,
              caducar: () => _cerrar(caducada: true),
              abrirAjustes: (context) => _ajustes(context, sesion),
            ),
    );
  }
}

class Acceso extends StatefulWidget {
  const Acceso({
    super.key,
    required this.api,
    required this.alEntrar,
    this.aviso,
  });
  final AveriaApi api;
  final ValueChanged<Sesion> alEntrar;
  final String? aviso;

  @override
  State<Acceso> createState() => _AccesoState();
}

class _AccesoState extends State<Acceso> {
  final _formulario = GlobalKey<FormState>();
  final _nombre = TextEditingController();
  final _email = TextEditingController();
  final _clave = TextEditingController();
  final _repetir = TextEditingController();
  bool _registro = false;
  bool _ocupado = false;
  bool _mostrarClave = false;
  String? _aviso;

  @override
  void dispose() {
    _nombre.dispose();
    _email.dispose();
    _clave.dispose();
    _repetir.dispose();
    super.dispose();
  }

  Future<void> _enviar() async {
    if (_ocupado || !_formulario.currentState!.validate()) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _ocupado = true;
      _aviso = null;
    });
    try {
      if (_registro) {
        await widget.api.registrar(
          _nombre.text.trim(),
          _email.text.trim(),
          _clave.text,
        );
        if (!mounted) return;
        _clave.clear();
        _repetir.clear();
        setState(() {
          _registro = false;
          _mostrarClave = false;
          _aviso = 'Cuenta creada. Ya puedes iniciar sesión.';
        });
      } else {
        final sesion = await widget.api.entrar(_email.text.trim(), _clave.text);
        if (mounted) widget.alEntrar(sesion);
      }
    } on ErrorApi catch (e) {
      if (mounted) setState(() => _aviso = e.mensaje);
    } finally {
      if (mounted) setState(() => _ocupado = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final aviso = _aviso ?? widget.aviso;
    return Scaffold(
      body: DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              tema.colorScheme.surface,
              tema.colorScheme.primaryContainer,
            ],
          ),
        ),
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(20),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 380),
                child: AutofillGroup(
                  child: Form(
                    key: _formulario,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Icon(
                          Icons.engineering,
                          size: 72,
                          color: tema.colorScheme.primary,
                        ),
                        Text(
                          'AverIA',
                          textAlign: TextAlign.center,
                          style: tema.textTheme.displaySmall,
                        ),
                        const SizedBox(height: 24),
                        if (_registro) ...[
                          TextFormField(
                            controller: _nombre,
                            enabled: !_ocupado,
                            autofillHints: const [AutofillHints.name],
                            textInputAction: TextInputAction.next,
                            decoration: const InputDecoration(
                              labelText: 'Nombre',
                            ),
                            validator: (v) => v!.trim().isEmpty
                                ? 'Introduce tu nombre.'
                                : null,
                          ),
                          const SizedBox(height: 12),
                        ],
                        TextFormField(
                          controller: _email,
                          enabled: !_ocupado,
                          autofillHints: const [
                            AutofillHints.username,
                            AutofillHints.email,
                          ],
                          textInputAction: TextInputAction.next,
                          keyboardType: TextInputType.emailAddress,
                          decoration: const InputDecoration(labelText: 'Email'),
                          validator: (v) =>
                              RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
                                  .hasMatch(v!.trim())
                              ? null
                              : 'Introduce un email válido.',
                        ),
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: _clave,
                          enabled: !_ocupado,
                          obscureText: !_mostrarClave,
                          autofillHints: [
                            _registro
                                ? AutofillHints.newPassword
                                : AutofillHints.password,
                          ],
                          textInputAction: _registro
                              ? TextInputAction.next
                              : TextInputAction.done,
                          onFieldSubmitted: (_) {
                            if (!_registro) _enviar();
                          },
                          decoration: InputDecoration(
                            labelText: 'Contraseña',
                            suffixIcon: IconButton(
                              tooltip: _mostrarClave
                                  ? 'Ocultar contraseña'
                                  : 'Mostrar contraseña',
                              onPressed: () => setState(
                                () => _mostrarClave = !_mostrarClave,
                              ),
                              icon: Icon(
                                _mostrarClave
                                    ? Icons.visibility_off
                                    : Icons.visibility,
                              ),
                            ),
                          ),
                          validator: (v) {
                            if (v!.isEmpty) return 'Introduce tu contraseña.';
                            if (_registro && v.runes.length < 8) {
                              return 'Usa al menos 8 caracteres.';
                            }
                            return null;
                          },
                        ),
                        if (_registro) ...[
                          const SizedBox(height: 12),
                          TextFormField(
                            controller: _repetir,
                            enabled: !_ocupado,
                            obscureText: !_mostrarClave,
                            onFieldSubmitted: (_) => _enviar(),
                            decoration: const InputDecoration(
                              labelText: 'Repite la contraseña',
                            ),
                            validator: (v) => v != _clave.text
                                ? 'Las contraseñas no coinciden.'
                                : null,
                          ),
                        ],
                        if (aviso != null)
                          Padding(
                            padding: const EdgeInsets.only(top: 12),
                            child: Semantics(
                              liveRegion: true,
                              child: Text(aviso),
                            ),
                          ),
                        const SizedBox(height: 20),
                        FilledButton(
                          onPressed: _ocupado ? null : _enviar,
                          child: Text(
                            _ocupado
                                ? 'Conectando…'
                                : (_registro
                                      ? 'Crear cuenta'
                                      : 'Iniciar sesión'),
                          ),
                        ),
                        TextButton(
                          onPressed: _ocupado
                              ? null
                              : () {
                                  _formulario.currentState?.reset();
                                  _clave.clear();
                                  _repetir.clear();
                                  setState(() {
                                    _registro = !_registro;
                                    _aviso = null;
                                    _mostrarClave = false;
                                  });
                                },
                          child: Text(
                            _registro
                                ? 'Volver al inicio de sesión'
                                : 'Registrarme',
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
