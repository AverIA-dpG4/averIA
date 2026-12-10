import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';

const _claveServidor = 'averia.url_servidor';

Future<Uri?> leerServidorGuardado() async {
  try {
    final url = await SharedPreferencesAsync().getString(_claveServidor);
    return url == null ? null : AveriaApi.validarServidor(url);
  } on Exception {
    return null;
  }
}

typedef CambioServidor = ({Uri? url});

class AjusteServidor extends StatefulWidget {
  const AjusteServidor({
    super.key,
    required this.actual,
    required this.enSesion,
  });

  final Uri? actual;
  final bool enSesion;

  @override
  State<AjusteServidor> createState() => _AjusteServidorState();
}

class _AjusteServidorState extends State<AjusteServidor> {
  late final _url = TextEditingController(text: widget.actual?.toString());
  bool _guardando = false;
  String? _error;

  @override
  void dispose() {
    _url.dispose();
    super.dispose();
  }

  Future<void> _guardar({bool restablecer = false}) async {
    if (_guardando) return;
    Uri? servidor;
    if (!restablecer) {
      try {
        servidor = AveriaApi.validarServidor(_url.text);
      } on ErrorApi catch (error) {
        setState(() => _error = error.mensaje);
        return;
      }
    }

    setState(() {
      _guardando = true;
      _error = null;
    });
    try {
      final preferencias = SharedPreferencesAsync();
      if (servidor == null) {
        await preferencias.remove(_claveServidor);
      } else {
        await preferencias.setString(_claveServidor, servidor.toString());
      }
      if (mounted && ModalRoute.of(context)?.isCurrent == true) {
        Navigator.of(context).pop<CambioServidor>((url: servidor));
      }
    } on Exception {
      if (!mounted) return;
      setState(() {
        _guardando = false;
        _error = 'No se pudo guardar la URL. Inténtalo de nuevo.';
      });
    }
  }

  @override
  Widget build(BuildContext context) => PopScope(
    canPop: !_guardando,
    child: AlertDialog(
      title: const Text('Configurar servidor'),
      scrollable: true,
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (widget.enSesion) ...[
            const Text('Si cambias de servidor, tendrás que iniciar sesión.'),
            const SizedBox(height: 12),
          ],
          TextField(
            controller: _url,
            enabled: !_guardando,
            keyboardType: TextInputType.url,
            textInputAction: TextInputAction.done,
            autocorrect: false,
            enableSuggestions: false,
            onSubmitted: (_) => _guardar(),
            decoration: InputDecoration(
              labelText: 'URL del servidor',
              hintText: AveriaApi.permiteHttpLocal
                  ? 'http://192.168.1.23:8002'
                  : 'https://servidor.ejemplo:8443',
              errorText: _error,
              errorMaxLines: 3,
            ),
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: _guardando ? null : () => _guardar(restablecer: true),
          child: const Text('Usar valor de compilación'),
        ),
        TextButton(
          onPressed: _guardando ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancelar'),
        ),
        FilledButton(
          onPressed: _guardando ? null : _guardar,
          child: const Text('Guardar'),
        ),
      ],
    ),
  );
}
