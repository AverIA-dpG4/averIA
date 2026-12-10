import 'dart:async';

import 'package:flutter/material.dart';

import 'api.dart';
import 'chat.dart';

void main() => runApp(const AveriaApp());

class ArsoftColors {
  static const navyDeep = Color(0xFF03152E);
  static const navySurface = Color(0xFF091E3A);
  static const navyElevated = Color(0xFF0F294A);
  static const electricBlue = Color(0xFF0080FF);
  static const cyanAccent = Color(0xFF38BDF8);
  static const iceBackground = Color(0xFFF4F7FB);
  static const slateBorder = Color(0xFF1E3A5F);

  static BoxDecoration fondoDegradado(BuildContext context, Color acento) {
    final esOscuro = Theme.of(context).brightness == Brightness.dark;
    return BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topRight,
        end: Alignment.bottomLeft,
        stops: const [0.30, 1.0],
        colors: esOscuro
            ? [
                navyDeep,
                Color.alphaBlend(acento.withValues(alpha: 0.28), navyDeep),
              ]
            : [
                Colors.white,
                Color.alphaBlend(acento.withValues(alpha: 0.24), iceBackground),
              ],
      ),
    );
  }
}

class LogoAveria extends StatelessWidget {
  const LogoAveria({super.key, this.size = 64, this.borderRadius = 16});
  final double size;
  final double borderRadius;

  @override
  Widget build(BuildContext context) {
    final esOscuro = Theme.of(context).brightness == Brightness.dark;
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: ArsoftColors.navyDeep,
        borderRadius: BorderRadius.circular(borderRadius),
        border: Border.all(
          color: esOscuro
              ? ArsoftColors.electricBlue.withValues(alpha: 0.4)
              : const Color(0xFFCBD5E1),
          width: 1.2,
        ),
        boxShadow: [
          BoxShadow(
            color: ArsoftColors.navyDeep.withValues(alpha: 0.12),
            blurRadius: 12,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      clipBehavior: Clip.antiAlias,
      child: Image.asset(
        'assets/icon/averia_icon.png',
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => Center(
          child: Icon(
            Icons.precision_manufacturing_rounded,
            size: size * 0.55,
            color: ArsoftColors.cyanAccent,
          ),
        ),
      ),
    );
  }
}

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
  ThemeMode _modo = ThemeMode.light;
  Color _color = ArsoftColors.electricBlue;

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
    return MaterialApp(
      title: 'AverIA · ARSOFT',
      navigatorKey: _navegador,
      debugShowCheckedModeBanner: false,
      themeMode: _modo,
      theme: _tema(Brightness.light),
      darkTheme: _tema(Brightness.dark),
      home: sesion == null
          ? Acceso(
              api: widget.api,
              aviso: _aviso,
              colorAcento: _color,
              alEntrar: (sesion) => setState(() => _sesion = sesion),
            )
          : ChatScreen(
              api: widget.api,
              sesion: sesion,
              colorAcento: _color,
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
    required this.colorAcento,
    this.aviso,
  });
  final AveriaApi api;
  final ValueChanged<Sesion> alEntrar;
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
  bool _aceptaPrivacidad = false;
  String? _aviso;

  @override
  void dispose() {
    _nombre.dispose();
    _email.dispose();
    _clave.dispose();
    _repetir.dispose();
    super.dispose();
  }

  void _mostrarPoliticaPrivacidad() {
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: Row(
          children: [
            Icon(Icons.privacy_tip_outlined, color: widget.colorAcento),
            const SizedBox(width: 10),
            const Expanded(child: Text('Protección de Datos · RGPD')),
          ],
        ),
        content: const SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                'Información básica sobre Protección de Datos:',
                style: TextStyle(fontWeight: FontWeight.bold),
              ),
              SizedBox(height: 12),
              Text('• Responsable: ARSOFT / Proyecto AverIA.'),
              SizedBox(height: 6),
              Text(
                '• Finalidad: Gestión del acceso de usuarios, autenticación y almacenamiento de consultas técnicas para el diagnóstico de averías.',
              ),
              SizedBox(height: 6),
              Text(
                '• Legitimación: Consentimiento expreso del interesado y ejecución de la relación laboral o académica.',
              ),
              SizedBox(height: 6),
              Text(
                '• Conservación y cesión: Los datos se almacenan de forma segura en los servidores internos del sistema y no se cederán a terceros salvo obligación legal.',
              ),
              SizedBox(height: 6),
              Text(
                '• Derechos: Puedes ejercer tus derechos de acceso, rectificación, supresión y oposición contactando con el administrador del sistema.',
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Cerrar'),
          ),
          FilledButton(
            onPressed: () {
              setState(() {
                _aceptaPrivacidad = true;
                _aviso = null;
              });
              Navigator.of(context).pop();
            },
            child: const Text('Aceptar y continuar'),
          ),
        ],
      ),
    );
  }

  Future<void> _enviar() async {
    if (_ocupado || !_formulario.currentState!.validate()) return;
    if (!_aceptaPrivacidad) {
      setState(() {
        _aviso = 'Debes aceptar la política de privacidad y protección de datos.';
      });
      return;
    }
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
                            const Center(child: LogoAveria(size: 80)),
                            const SizedBox(height: 16),
                            Text(
                              'AverIA',
                              textAlign: TextAlign.center,
                              style: tema.textTheme.headlineMedium?.copyWith(
                                fontWeight: FontWeight.w800,
                                letterSpacing: 0.5,
                              ),
                            ),
                            const SizedBox(height: 4),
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
                                autofillHints: const [AutofillHints.name],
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
                              autofillHints: const [
                                AutofillHints.username,
                                AutofillHints.email,
                              ],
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
                            const SizedBox(height: 16),
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.center,
                              children: [
                                SizedBox(
                                  width: 24,
                                  height: 24,
                                  child: Checkbox(
                                    value: _aceptaPrivacidad,
                                    onChanged: _ocupado
                                        ? null
                                        : (valor) => setState(() {
                                              _aceptaPrivacidad = valor ?? false;
                                              if (_aceptaPrivacidad) {
                                                _aviso = null;
                                              }
                                            }),
                                  ),
                                ),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Wrap(
                                    crossAxisAlignment: WrapCrossAlignment.center,
                                    children: [
                                      Text(
                                        'Acepto el almacenamiento y tratamiento de mis datos según la ',
                                        style: tema.textTheme.bodySmall,
                                      ),
                                      InkWell(
                                        onTap: _mostrarPoliticaPrivacidad,
                                        child: Text(
                                          'Política de Privacidad',
                                          style: tema.textTheme.bodySmall?.copyWith(
                                            color: widget.colorAcento,
                                            fontWeight: FontWeight.w600,
                                            decoration: TextDecoration.underline,
                                          ),
                                        ),
                                      ),
                                      Text('.', style: tema.textTheme.bodySmall),
                                    ],
                                  ),
                                ),
                              ],
                            ),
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