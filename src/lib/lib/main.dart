import 'dart:async';

import 'package:flutter/material.dart';

import 'api.dart';
import 'branding.dart';
import 'chat.dart';
import 'servidor.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final servidor = await leerServidorGuardado();
  runApp(AveriaApp(servidorGuardado: servidor));
}

class AveriaApp extends StatefulWidget {
  const AveriaApp({
    super.key,
    this.api = const AveriaApi(),
    this.servidorGuardado,
  });

  final AveriaApi api;
  final Uri? servidorGuardado;

  @override
  State<AveriaApp> createState() => _AveriaAppState();
}

class _AveriaAppState extends State<AveriaApp> {
  final _navegador = GlobalKey<NavigatorState>();
  late AveriaApi _api = widget.servidorGuardado == null
      ? widget.api
      : widget.api.enServidor(widget.servidorGuardado!);
  Sesion? _sesion;
  bool _editandoServidor = false;
  String? _aviso;
  ThemeMode _modo = ThemeMode.light;
  Color _color = ArsoftColors.electricBlue;

  Uri? _servidorValido(AveriaApi api) {
    try {
      return api.servidor;
    } on ErrorApi {
      return null;
    }
  }

  Future<void> _cambiarServidor(BuildContext context) async {
    final anterior = _api;
    _editandoServidor = true;
    final CambioServidor? cambio;
    try {
      cambio = await showDialog<CambioServidor>(
        context: context,
        barrierDismissible: false,
        builder: (_) => AjusteServidor(
          actual: _servidorValido(anterior),
          enSesion: _sesion != null,
        ),
      );
    } finally {
      _editandoServidor = false;
    }
    if (!mounted) return;
    if (_sesion == null) {
      _navegador.currentState?.popUntil((ruta) => ruta.isFirst);
    }
    if (cambio == null) return;

    final url = cambio.url;
    final nueva = url == null ? widget.api : widget.api.enServidor(url);
    if (_servidorValido(nueva) == _servidorValido(anterior)) return;

    final sesion = _sesion;
    if (sesion != null) {
      _navegador.currentState?.popUntil((ruta) => ruta.isFirst);
    }
    setState(() {
      _api = nueva;
      _sesion = null;
      _aviso = sesion == null
          ? null
          : 'Servidor cambiado. Vuelve a iniciar sesión.';
    });
    if (sesion != null) {
      unawaited(anterior.salir(sesion).onError<ErrorApi>((_, _) {}));
    }
  }

  void _cerrar({required bool caducada}) {
    final sesion = _sesion;
    if (sesion == null) return;
    if (!_editandoServidor) {
      _navegador.currentState?.popUntil((ruta) => ruta.isFirst);
    }
    setState(() {
      _sesion = null;
      _aviso = caducada ? 'La sesión ha caducado. Vuelve a entrar.' : null;
    });
    if (!caducada) {
      unawaited(_api.salir(sesion).onError<ErrorApi>((_, _) {}));
    }
  }

  void _ajustes(BuildContext context, Sesion sesion) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (context) {
          return StatefulBuilder(
            builder: (context, setStateRuta) {
              final tema = Theme.of(context);
              final esOscuro = tema.brightness == Brightness.dark;
              return DecoratedBox(
                decoration: ArsoftColors.fondoDegradado(context, _color),
                child: Scaffold(
                  backgroundColor: Colors.transparent,
                  appBar: AppBar(title: const Text('Perfil y ajustes')),
                  body: Center(
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 640),
                      child: ListView(
                        padding: const EdgeInsets.all(20),
                        children: [
                          Card(
                            child: ListTile(
                              leading: CircleAvatar(
                                backgroundColor: _color.withValues(alpha: 0.18),
                                foregroundColor: _color,
                                child: const Icon(Icons.person),
                              ),
                              title: Text(
                                sesion.usuario['name'] as String,
                                style: const TextStyle(
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                              subtitle: Text(sesion.usuario['email'] as String),
                            ),
                          ),
                          const SizedBox(height: 16),
                          Card(
                            child: SwitchListTile(
                              title: const Text('Modo oscuro'),
                              subtitle: const Text(
                                'Cambiar entre estética clara y nocturna',
                              ),
                              value: esOscuro,
                              onChanged: (oscuro) {
                                setState(
                                  () => _modo = oscuro
                                      ? ThemeMode.dark
                                      : ThemeMode.light,
                                );
                                setStateRuta(() {});
                              },
                            ),
                          ),
                          const Divider(height: 32),
                          Text(
                            'Color de ambiente y acento',
                            style: tema.textTheme.titleSmall?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 12),
                          Wrap(
                            spacing: 10,
                            runSpacing: 10,
                            children: [
                              for (final (nombre, color) in const [
                                ('Azul ARSOFT', ArsoftColors.electricBlue),
                                ('Marino Profundo', Color(0xFF0A3673)),
                                ('Cian Tech', Color(0xFF00A8E8)),
                                ('Gris Acero', Color(0xFF455A64)),
                              ])
                                ChoiceChip(
                                  avatar: CircleAvatar(
                                    backgroundColor: color,
                                    radius: 8,
                                  ),
                                  label: Text(nombre),
                                  selected: _color == color,
                                  selectedColor: color.withValues(alpha: 0.22),
                                  side: BorderSide(
                                    color: _color == color
                                        ? color
                                        : tema.colorScheme.outlineVariant,
                                    width: _color == color ? 1.5 : 1,
                                  ),
                                  onSelected: (_) {
                                    setState(() => _color = color);
                                    setStateRuta(() {});
                                  },
                                ),
                            ],
                          ),
                          const Divider(height: 40),
                          ListTile(
                            leading: const Icon(Icons.dns_outlined),
                            title: const Text('URL del servidor'),
                            subtitle: Text(
                              _servidorValido(_api)?.toString() ??
                                  'Configurar servidor',
                            ),
                            onTap: () => _cambiarServidor(context),
                          ),
                          const SizedBox(height: 12),
                          OutlinedButton.icon(
                            onPressed: () => _cerrar(caducada: false),
                            icon: const Icon(Icons.logout),
                            label: const Text('Cerrar sesión'),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              );
            },
          );
        },
      ),
    );
  }

  ThemeData _tema(Brightness brillo) {
    final esOscuro = brillo == Brightness.dark;
    final esquemaBase = ColorScheme.fromSeed(
      seedColor: _color,
      brightness: brillo,
    );

    final esquema = esOscuro
        ? esquemaBase.copyWith(
            primary: _color,
            onPrimary: Colors.white,
            primaryContainer: Color.alphaBlend(
              _color.withValues(alpha: 0.35),
              ArsoftColors.navySurface,
            ),
            onPrimaryContainer: Colors.white,
            secondary: _color,
            surface: ArsoftColors.navyDeep,
            surfaceContainerLow: const Color(0xFF061A36),
            surfaceContainer: ArsoftColors.navySurface,
            surfaceContainerHigh: ArsoftColors.navyElevated,
            outlineVariant: ArsoftColors.slateBorder,
          )
        : esquemaBase.copyWith(
            primary: _color,
            onPrimary: Colors.white,
            primaryContainer: _color.withValues(alpha: 0.16),
            onPrimaryContainer: ArsoftColors.navyDeep,
            secondary: _color,
            surface: ArsoftColors.iceBackground,
            surfaceContainerLow: Colors.white,
            surfaceContainer: Colors.white,
            surfaceContainerHigh: const Color(0xFFE8EEF6),
            outlineVariant: const Color(0xFFCBD5E1),
          );

    return ThemeData(
      useMaterial3: true,
      colorScheme: esquema,
      scaffoldBackgroundColor: esquema.surface,
      appBarTheme: AppBarTheme(
        backgroundColor: esOscuro
            ? ArsoftColors.navySurface.withValues(alpha: 0.9)
            : Colors.white.withValues(alpha: 0.92),
        foregroundColor: esOscuro ? Colors.white : ArsoftColors.navyDeep,
        elevation: 0,
        scrolledUnderElevation: 1,
        surfaceTintColor: Colors.transparent,
        shape: Border(
          bottom: BorderSide(color: esquema.outlineVariant, width: 1),
        ),
      ),
      drawerTheme: DrawerThemeData(
        backgroundColor: esOscuro ? ArsoftColors.navySurface : Colors.white,
        surfaceTintColor: Colors.transparent,
      ),
      cardTheme: CardThemeData(
        color: esOscuro
            ? ArsoftColors.navySurface.withValues(alpha: 0.92)
            : Colors.white.withValues(alpha: 0.95),
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: esquema.outlineVariant, width: 1),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: _color,
          foregroundColor: Colors.white,
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: const TextStyle(fontWeight: FontWeight.w600),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: esOscuro
            ? ArsoftColors.navyElevated
            : Colors.white.withValues(alpha: 0.95),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: esquema.outlineVariant),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: esquema.outlineVariant),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: _color, width: 1.8),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final sesion = _sesion;
    final api = _api;
    return MaterialApp(
      title: 'AverIA · ARSOFT',
      navigatorKey: _navegador,
      debugShowCheckedModeBanner: false,
      themeMode: _modo,
      theme: _tema(Brightness.light),
      darkTheme: _tema(Brightness.dark),
      home: sesion == null
          ? Acceso(
              key: ObjectKey(api),
              api: api,
              aviso: _aviso,
              colorAcento: _color,
              configurarServidor: _cambiarServidor,
              servidorActual: _servidorValido(api),
              alEntrar: (nuevaSesion) {
                if (identical(_api, api)) setState(() => _sesion = nuevaSesion);
              },
            )
          : ChatScreen(
              api: api,
              sesion: sesion,
              colorAcento: _color,
              caducar: () {
                if (identical(_sesion, sesion)) _cerrar(caducada: true);
              },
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
    required this.configurarServidor,
    required this.servidorActual,
    required this.colorAcento,
    this.aviso,
  });
  final AveriaApi api;
  final ValueChanged<Sesion> alEntrar;
  final ValueChanged<BuildContext> configurarServidor;
  final Uri? servidorActual;
  final Color colorAcento;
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
    final esOscuro = tema.brightness == Brightness.dark;
    final aviso = _aviso ?? widget.aviso;
    return DecoratedBox(
      decoration: ArsoftColors.fondoDegradado(context, widget.colorAcento),
      child: Scaffold(
        backgroundColor: Colors.transparent,
        body: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Card(
                  color: esOscuro
                      ? ArsoftColors.navySurface.withValues(alpha: 0.92)
                      : Colors.white.withValues(alpha: 0.96),
                  child: Padding(
                    padding: const EdgeInsets.all(28),
                    child: AutofillGroup(
                      child: Form(
                        key: _formulario,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            const Center(child: LogoAveria.completo()),
                            Text(
                              'ASISTENTE DE DIAGNÓSTICO TÉCNICO · ARSOFT',
                              textAlign: TextAlign.center,
                              style: tema.textTheme.labelSmall?.copyWith(
                                color: widget.colorAcento,
                                fontWeight: FontWeight.w700,
                                letterSpacing: 1.1,
                              ),
                            ),
                            const SizedBox(height: 28),
                            if (_registro) ...[
                              TextFormField(
                                controller: _nombre,
                                enabled: !_ocupado,
                                autofillHints: null,
                                textInputAction: TextInputAction.next,
                                decoration: const InputDecoration(
                                  labelText: 'Nombre',
                                  prefixIcon: Icon(Icons.badge_outlined),
                                ),
                                validator: (v) => v!.trim().isEmpty
                                    ? 'Introduce tu nombre.'
                                    : null,
                              ),
                              const SizedBox(height: 14),
                            ],
                            TextFormField(
                              controller: _email,
                              enabled: !_ocupado,
                              autofillHints: null,
                              textInputAction: TextInputAction.next,
                              keyboardType: TextInputType.emailAddress,
                              decoration: const InputDecoration(
                                labelText: 'Email corporativo',
                                prefixIcon: Icon(Icons.alternate_email),
                              ),
                              validator: (v) =>
                                  RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
                                      .hasMatch(v!.trim())
                                  ? null
                                  : 'Introduce un email válido.',
                            ),
                            const SizedBox(height: 14),
                            TextFormField(
                              controller: _clave,
                              enabled: !_ocupado,
                              obscureText: !_mostrarClave,
                              autofillHints: null,
                              textInputAction: _registro
                                  ? TextInputAction.next
                                  : TextInputAction.done,
                              onFieldSubmitted: (_) {
                                if (!_registro) _enviar();
                              },
                              decoration: InputDecoration(
                                labelText: 'Contraseña',
                                prefixIcon: const Icon(Icons.lock_outline),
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
                                if (v!.isEmpty) {
                                  return 'Introduce tu contraseña.';
                                }
                                if (_registro && v.runes.length < 8) {
                                  return 'Usa al menos 8 caracteres.';
                                }
                                return null;
                              },
                            ),
                            if (_registro) ...[
                              const SizedBox(height: 14),
                              TextFormField(
                                controller: _repetir,
                                enabled: !_ocupado,
                                autofillHints: null,
                                obscureText: !_mostrarClave,
                                onFieldSubmitted: (_) => _enviar(),
                                decoration: const InputDecoration(
                                  labelText: 'Repite la contraseña',
                                  prefixIcon: Icon(Icons.lock_reset),
                                ),
                                validator: (v) => v != _clave.text
                                    ? 'Las contraseñas no coinciden.'
                                    : null,
                              ),
                            ],
                            if (aviso != null)
                              Padding(
                                padding: const EdgeInsets.only(top: 14),
                                child: Container(
                                  padding: const EdgeInsets.all(10),
                                  decoration: BoxDecoration(
                                    color: tema.colorScheme.errorContainer
                                        .withValues(alpha: 0.35),
                                    borderRadius: BorderRadius.circular(8),
                                  ),
                                  child: Semantics(
                                    liveRegion: true,
                                    child: Text(
                                      aviso,
                                      textAlign: TextAlign.center,
                                    ),
                                  ),
                                ),
                              ),
                            const SizedBox(height: 22),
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
                            const SizedBox(height: 8),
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
                                    : '¿No tienes cuenta? Registrarme',
                              ),
                            ),
                            TextButton(
                              onPressed: _ocupado
                                  ? null
                                  : () => widget.configurarServidor(context),
                              child: Column(
                                children: [
                                  const Text('URL del servidor'),
                                  if (widget.servidorActual
                                      case final Uri servidor)
                                    Text(
                                      servidor.toString(),
                                      textAlign: TextAlign.center,
                                      maxLines: 2,
                                      overflow: TextOverflow.ellipsis,
                                      style: tema.textTheme.bodySmall,
                                    ),
                                ],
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
        ),
      ),
    );
  }
}
