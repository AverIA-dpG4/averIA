import 'package:flutter/material.dart';

import 'admin.dart';
import 'api.dart';
import 'interface.dart';

class ChatScreen extends StatefulWidget {
  const ChatScreen({
    super.key,
    required this.api,
    required this.sesion,
    required this.caducar,
    required this.abrirAjustes,
  });
  final AveriaApi api;
  final Sesion sesion;
  final VoidCallback caducar;
  final ValueChanged<BuildContext> abrirAjustes;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _texto = TextEditingController();
  List<Datos> _historial = [];
  List<Datos> _mensajes = [];
  Datos? _chat;
  bool _ocupado = false;
  bool _enviando = false;
  bool _cargandoHistorial = false;
  bool _falloHistorial = false;
  bool _falloLectura = false;
  final _votando = <int>{};

  AveriaApi get _api => widget.api;
  Sesion get _sesion => widget.sesion;
  int? get _id => _chat?['id'] as int?;

  @override
  void initState() {
    super.initState();
    _recargar();
  }

  @override
  void dispose() {
    _texto.dispose();
    super.dispose();
  }

  void _error(ErrorApi e) {
    if (!mounted) return;
    if (e.codigo == 401) {
      widget.caducar();
    } else {
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(e.mensaje)));
    }
  }

  Future<void> _recargar() async {
    if (_cargandoHistorial) return;
    setState(() => _cargandoHistorial = true);
    try {
      final chats = await _api.conversaciones(_sesion);
      if (!mounted) return;
      setState(() {
        _historial = chats;
        _falloHistorial = false;
        for (final chat in chats) {
          if (chat['id'] == _id) _chat = chat;
        }
      });
    } on ErrorApi catch (e) {
      if (!mounted) return;
      setState(() => _falloHistorial = true);
      _error(e);
    } finally {
      if (mounted) setState(() => _cargandoHistorial = false);
    }
  }

  Future<void> _abrir(Datos chat) async {
    if (_ocupado) return;
    if (chat['id'] != _id) _texto.clear();
    setState(() {
      _chat = chat;
      _ocupado = true;
      _falloLectura = false;
      _mensajes = [];
    });
    try {
      final mensajes = await _api.mensajes(_sesion, _id!);
      if (mounted) setState(() => _mensajes = mensajes);
    } on ErrorApi catch (e) {
      if (!mounted) return;
      setState(() => _falloLectura = true);
      _error(e);
    } finally {
      if (mounted) setState(() => _ocupado = false);
    }
  }

  Future<void> _nuevo() async {
    final filtros = await showDialog<(String?, String?)>(
      context: context,
      builder: (_) => const FiltrosChat(),
    );
    if (filtros == null || !mounted || _ocupado) return;
    setState(() => _ocupado = true);
    try {
      final chat = await _api.crearChat(_sesion, filtros.$1, filtros.$2);
      if (!mounted) return;
      _texto.clear();
      setState(() {
        _chat = chat;
        _mensajes = [];
        _falloLectura = false;
      });
      _recargar();
    } on ErrorApi catch (e) {
      _error(e);
    } finally {
      if (mounted) setState(() => _ocupado = false);
    }
  }

  Future<void> _enviar() async {
    final texto = _texto.text.trim();
    if (_ocupado ||
        _falloLectura ||
        texto.isEmpty ||
        texto.runes.length > 4000) {
      return;
    }
    final anteriores = _mensajes.length;
    setState(() {
      _ocupado = true;
      _enviando = true;
    });
    try {
      if (_id == null) {
        final nuevo = await _api.crearChat(_sesion, null, null);
        if (!mounted) return;
        setState(() => _chat = nuevo);
      }
      final turno = await _api.preguntar(_sesion, _id!, texto);
      if (!mounted) return;
      _texto.clear();
      setState(
        () => _mensajes.addAll([
          turno['usuario'] as Datos,
          turno['asistente'] as Datos,
        ]),
      );
    } on ErrorApi catch (e) {
      _error(e);
      if (mounted && e.codigo == 0 && _id != null) {
        try {
          final guardados = await _api.mensajes(_sesion, _id!);
          if (!mounted) return;
          if (guardados
              .skip(anteriores)
              .any((m) => m['rol'] == 'usuario' && m['contenido'] == texto)) {
            _texto.clear();
          }
          setState(() => _mensajes = guardados);
        } on ErrorApi catch (e) {
          _error(e);
        }
      }
    } finally {
      if (mounted) {
        setState(() {
          _ocupado = false;
          _enviando = false;
        });
        _recargar();
      }
    }
  }

  Future<void> _gestionar(String accion) async {
    final id = _id;
    if (id == null || _ocupado) return;
    if (accion == 'renombrar') {
      final titulo = await showDialog<String>(
        context: context,
        builder: (_) => TituloChat(titulo: tituloChat(_chat!)),
      );
      if (titulo == null || !mounted) return;
      setState(() => _ocupado = true);
      try {
        final chat = await _api.cambiarChat(_sesion, id, {'titulo': titulo});
        if (mounted) setState(() => _chat = chat);
      } on ErrorApi catch (e) {
        _error(e);
      } finally {
        if (mounted) setState(() => _ocupado = false);
      }
    } else {
      final archivar = accion == 'archivar';
      final confirmar = await confirmarAccion(
        context,
        archivar ? 'Archivar conversación' : 'Eliminar conversación',
        archivar
            ? 'La conversación saldrá de tu historial.'
            : 'La conversación dejará de estar disponible en tu historial.',
        archivar ? 'Archivar' : 'Eliminar',
      );
      if (!confirmar || !mounted) return;
      setState(() => _ocupado = true);
      try {
        if (archivar) {
          await _api.cambiarChat(_sesion, id, {'archivada': true});
        } else {
          await _api.borrarChat(_sesion, id);
        }
        if (!mounted) return;
        _texto.clear();
        setState(() {
          _chat = null;
          _mensajes = [];
          _falloLectura = false;
        });
      } on ErrorApi catch (e) {
        _error(e);
      } finally {
        if (mounted) setState(() => _ocupado = false);
      }
    }
    if (mounted) _recargar();
  }

  Future<void> _votar(Datos mensaje, bool util) async {
    final id = mensaje['id'] as int;
    setState(() => _votando.add(id));
    try {
      await _api.feedback(_sesion, id, util);
      if (mounted) setState(() => mensaje['util'] = util);
    } on ErrorApi catch (e) {
      _error(e);
    } finally {
      if (mounted) setState(() => _votando.remove(id));
    }
  }

  @override
  Widget build(BuildContext context) {
    final colores = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: const Text(
          'AverIA',
          style: TextStyle(fontWeight: FontWeight.bold),
        ),
        centerTitle: true,
        actions: [
          if (_sesion.esAdmin)
            IconButton(
              tooltip: 'Administración',
              icon: const Icon(Icons.admin_panel_settings_outlined),
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => Administracion(
                    api: _api,
                    sesion: _sesion,
                    caducar: widget.caducar,
                  ),
                ),
              ),
            ),
          IconButton(
            tooltip: 'Perfil y ajustes',
            icon: const Icon(Icons.settings_outlined),
            onPressed: () => widget.abrirAjustes(context),
          ),
        ],
      ),
      drawer: Drawer(
        child: SafeArea(
          child: ListView(
            padding: const EdgeInsets.all(12),
            children: [
              ListTile(
                title: const Text('Historial de diagnósticos'),
                trailing: IconButton(
                  tooltip: 'Actualizar historial',
                  icon: const Icon(Icons.refresh),
                  onPressed: _cargandoHistorial ? null : _recargar,
                ),
              ),
              FilledButton.icon(
                onPressed: _ocupado
                    ? null
                    : () {
                        Navigator.pop(context);
                        _nuevo();
                      },
                icon: const Icon(Icons.add),
                label: const Text('Nueva conversación'),
              ),
              if (_cargandoHistorial) const LinearProgressIndicator(),
              if (_falloHistorial)
                const ListTile(
                  title: Text('No se pudo actualizar el historial.'),
                ),
              if (!_falloHistorial && !_cargandoHistorial && _historial.isEmpty)
                const ListTile(title: Text('Aún no tienes conversaciones.')),
              for (final chat in _historial)
                ListTile(
                  selected: chat['id'] == _id,
                  enabled: !_ocupado,
                  leading: const Icon(Icons.chat_bubble_outline),
                  title: Text(
                    tituloChat(chat),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  onTap: () {
                    Navigator.pop(context);
                    _abrir(chat);
                  },
                ),
            ],
          ),
        ),
      ),
      body: DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [colores.surface, colores.surfaceContainerLow],
          ),
        ),
        child: SafeArea(
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 840),
              child: Column(
                children: [
                  if (_chat != null)
                    ListTile(
                      title: Text(tituloChat(_chat!)),
                      subtitle: Text(
                        "${_chat!['version_sistema'] ?? 'Todas las versiones'} · "
                        "${_chat!['subsistema'] ?? 'Todos los circuitos'}",
                      ),
                      trailing: PopupMenuButton<String>(
                        tooltip: 'Opciones de conversación',
                        enabled: !_ocupado,
                        onSelected: _gestionar,
                        itemBuilder: (_) => const [
                          PopupMenuItem(
                            value: 'renombrar',
                            child: Text('Renombrar'),
                          ),
                          PopupMenuItem(
                            value: 'archivar',
                            child: Text('Archivar'),
                          ),
                          PopupMenuItem(
                            value: 'eliminar',
                            child: Text('Eliminar'),
                          ),
                        ],
                      ),
                    ),
                  if (_ocupado) const LinearProgressIndicator(),
                  Expanded(
                    child: _falloLectura
                        ? Center(
                            child: OutlinedButton(
                              onPressed: () => _abrir(_chat!),
                              child: const Text('Volver a cargar los mensajes'),
                            ),
                          )
                        : _mensajes.isEmpty
                        ? Center(
                            child: Padding(
                              padding: const EdgeInsets.all(24),
                              child: Text(
                                _enviando ? 'Consultando el manual…' : 'Describe la avería, el código o el procedimiento que buscas.',
                                textAlign: TextAlign.center,
                              ),
                            ),
                          )
                        : ListView.builder(
                            reverse: true,
                            padding: const EdgeInsets.all(12),
                            itemCount: _mensajes.length,
                            itemBuilder: (_, i) {
                              final mensaje =
                                  _mensajes[_mensajes.length - 1 - i];
                              final id = mensaje['id'] as int;
                              return Burbuja(
                                mensaje: mensaje,
                                votar: _votando.contains(id) || _ocupado
                                    ? null
                                    : (util) => _votar(mensaje, util),
                              );
                            },
                          ),
                  ),
                  if (_enviando && _mensajes.isNotEmpty)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 6),
                      child: Text('Consultando el manual…'),
                    ),
                  Padding(
                    padding: const EdgeInsets.fromLTRB(12, 6, 12, 12),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(
                          child: TextField(
                            controller: _texto,
                            enabled: !_ocupado && !_falloLectura,
                            textInputAction: TextInputAction.send,
                            minLines: 1,
                            maxLines: 4,
                            maxLength: 4000,
                            onSubmitted: (_) => _enviar(),
                            decoration: const InputDecoration(
                              labelText: 'Pregunta para AverIA',
                              counterText: '',
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        ValueListenableBuilder(
                          valueListenable: _texto,
                          builder: (_, valor, _) => IconButton.filled(
                            tooltip: 'Enviar pregunta',
                            onPressed:
                                _ocupado ||
                                    _falloLectura ||
                                    valor.text.trim().isEmpty
                                ? null
                                : _enviar,
                            icon: const Icon(Icons.send),
                          ),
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
    );
  }
}

class FiltrosChat extends StatefulWidget {
  const FiltrosChat({super.key});

  @override
  State<FiltrosChat> createState() => _FiltrosChatState();
}

class _FiltrosChatState extends State<FiltrosChat> {
  String _version = '';
  String _circuito = '';

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Nueva conversación'),
    scrollable: true,
    content: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        DropdownButtonFormField<String>(
          initialValue: _version,
          decoration: const InputDecoration(labelText: 'Versión del vehículo'),
          items: const [
            DropdownMenuItem(value: '', child: Text('Todas')),
            DropdownMenuItem(value: 'V1.0', child: Text('V1.0')),
            DropdownMenuItem(value: 'V1.1', child: Text('V1.1')),
            DropdownMenuItem(value: 'V2.0', child: Text('V2.0')),
          ],
          onChanged: (valor) => setState(() => _version = valor!),
        ),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(
          initialValue: _circuito,
          decoration: const InputDecoration(labelText: 'Circuito'),
          items: const [
            DropdownMenuItem(value: '', child: Text('Todos')),
            DropdownMenuItem(value: 'CIR-01', child: Text('CIR-01')),
            DropdownMenuItem(value: 'CIR-02', child: Text('CIR-02')),
            DropdownMenuItem(value: 'CIR-03', child: Text('CIR-03')),
          ],
          onChanged: (valor) => setState(() => _circuito = valor!),
        ),
      ],
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Cancelar'),
      ),
      FilledButton(
        onPressed: () => Navigator.pop(context, (
          _version.isEmpty ? null : _version,
          _circuito.isEmpty ? null : _circuito,
        )),
        child: const Text('Crear conversación'),
      ),
    ],
  );
}

class TituloChat extends StatefulWidget {
  const TituloChat({super.key, required this.titulo});
  final String titulo;

  @override
  State<TituloChat> createState() => _TituloChatState();
}

class _TituloChatState extends State<TituloChat> {
  late final _campo = TextEditingController(text: widget.titulo);

  @override
  void dispose() {
    _campo.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Renombrar conversación'),
    scrollable: true,
    content: TextField(controller: _campo, autofocus: true, maxLength: 120),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Cancelar'),
      ),
      ValueListenableBuilder(
        valueListenable: _campo,
        builder: (_, valor, _) => FilledButton(
          onPressed: valor.text.trim().isEmpty
              ? null
              : () => Navigator.pop(context, valor.text.trim()),
          child: const Text('Guardar'),
        ),
      ),
    ],
  );
}
