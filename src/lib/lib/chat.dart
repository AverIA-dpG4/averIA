import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'admin.dart';
import 'api.dart';
import 'branding.dart';
import 'interface.dart';
import 'visor_pdf.dart';

class ChatScreen extends StatefulWidget {
  const ChatScreen({
    super.key,
    required this.api,
    required this.sesion,
    required this.colorAcento,
    required this.caducar,
    required this.abrirAjustes,
  });
  final AveriaApi api;
  final Sesion sesion;
  final Color colorAcento;
  final VoidCallback caducar;
  final ValueChanged<BuildContext> abrirAjustes;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  static const _sugerenciasPorGrupo = 4;
  final _texto = TextEditingController();
  List<Datos> _historial = [];
  List<Datos> _mensajes = [];
  List<String> _sugerencias = [];
  int _grupoSugerencias = 0;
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
    _cargarSugerencias();
  }

  Future<void> _cargarSugerencias() async {
    try {
      final contenido = await rootBundle.loadString('assets/sugerencias.json');
      final datos = jsonDecode(contenido);
      if (datos is! List) throw const FormatException('Se esperaba una lista.');
      final sugerencias =
          datos
              .whereType<String>()
              .map((texto) => texto.trim())
              .where((texto) => texto.isNotEmpty && texto.runes.length <= 4000)
              .toSet()
              .toList()
            ..shuffle();
      if (mounted) setState(() => _sugerencias = sugerencias);
    } on FormatException catch (error) {
      debugPrint('No se pudieron leer las sugerencias: $error');
    } on FlutterError catch (error) {
      debugPrint('No se pudieron cargar las sugerencias: $error');
    }
  }

  bool get _hayMasSugerencias => _sugerencias.length > _sugerenciasPorGrupo;

  void _cambiarGrupo() {
    final siguiente = _grupoSugerencias + _sugerenciasPorGrupo;
    _grupoSugerencias = siguiente < _sugerencias.length ? siguiente : 0;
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
    final filtros = await showDialog<String>(
      context: context,
      builder: (_) => const FiltrosChat(),
    );
    if (filtros == null || !mounted || _ocupado) return;
    setState(() => _ocupado = true);
    try {
      final chat = await _api.crearChat(
        _sesion,
        filtros.isEmpty ? null : filtros,
      );
      if (!mounted) return;
      _texto.clear();
      setState(() {
        _chat = chat;
        _mensajes = [];
        _falloLectura = false;
        _cambiarGrupo();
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
        final nuevo = await _api.crearChat(_sesion, null);
        if (!mounted) return;
        setState(() => _chat = nuevo);
      }
      final turno = await _api.preguntar(_sesion, _id!, texto);
      if (!mounted) return;
      _texto.clear();
      setState(
        () => _mensajes.addAll([
          turno['user_message'] as Datos,
          turno['assistant_message'] as Datos,
        ]),
      );
    } on ErrorApi catch (e) {
      _error(e);
      if (mounted &&
          _id != null &&
          (e.codigo == 0 || const {502, 503, 504}.contains(e.codigo))) {
        try {
          final guardados = await _api.mensajes(_sesion, _id!);
          if (!mounted) return;
          if (guardados
              .skip(anteriores)
              .any((m) => m['sender'] == 'user' && m['content'] == texto)) {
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
        final chat = await _api.cambiarChat(_sesion, id, {'title': titulo});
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
          await _api.cambiarChat(_sesion, id, {'is_archived': true});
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
    await _guardarValoracion(mensaje, util, mensaje['comment'] as String?);
  }

  Future<void> _editarValoracion(Datos mensaje) async {
    final borrador = await showDialog<({bool util, String? comentario})>(
      context: context,
      builder: (_) => EditorValoracion(
        util: mensaje['is_useful'] as bool?,
        comentario: mensaje['comment'] as String?,
      ),
    );
    if (!mounted || borrador == null) return;
    await _guardarValoracion(mensaje, borrador.util, borrador.comentario);
  }

  Future<void> _guardarValoracion(
    Datos mensaje,
    bool util,
    String? comentario,
  ) async {
    final id = mensaje['id'] as int;
    if (_ocupado || _votando.contains(id)) return;
    setState(() => _votando.add(id));
    try {
      await _api.feedback(_sesion, id, util, comentario: comentario);
      if (mounted) {
        setState(() {
          mensaje['is_useful'] = util;
          mensaje['comment'] = comentario;
        });
      }
    } on ErrorApi catch (e) {
      _error(e);
    } finally {
      if (mounted) setState(() => _votando.remove(id));
    }
  }

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final colores = tema.colorScheme;
    final esOscuro = tema.brightness == Brightness.dark;

    return DecoratedBox(
      decoration: ArsoftColors.fondoDegradado(context, widget.colorAcento),
      child: Scaffold(
        backgroundColor: Colors.transparent,
        appBar: AppBar(
          title: const Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              LogoAveria(size: 32, borderRadius: 8),
              SizedBox(width: 10),
              Flexible(
                child: Text(
                  'AverIA',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontWeight: FontWeight.w800,
                    letterSpacing: 0.4,
                  ),
                ),
              ),
            ],
          ),
          centerTitle: true,
          actions: [
            IconButton(
              tooltip: 'Nueva consulta',
              icon: const Icon(Icons.add_comment_outlined),
              onPressed: _ocupado ? null : _nuevo,
            ),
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
            child: Column(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 16, 12, 12),
                  child: Row(
                    children: [
                      const LogoAveria(size: 38, borderRadius: 10),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'AverIA',
                              style: tema.textTheme.titleMedium?.copyWith(
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                            Text(
                              'Diagnóstico Industrial',
                              style: tema.textTheme.bodySmall?.copyWith(
                                color: colores.secondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                      IconButton(
                        tooltip: 'Actualizar historial',
                        icon: const Icon(Icons.refresh),
                        onPressed: _cargandoHistorial ? null : _recargar,
                      ),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  child: SizedBox(
                    width: double.infinity,
                    child: FilledButton.icon(
                      onPressed: _ocupado
                          ? null
                          : () {
                              Navigator.pop(context);
                              _nuevo();
                            },
                      icon: const Icon(Icons.add),
                      label: const Text('Nueva conversación'),
                    ),
                  ),
                ),
                const SizedBox(height: 8),
                if (_cargandoHistorial) const LinearProgressIndicator(),
                Expanded(
                  child: ListView(
                    padding: const EdgeInsets.all(12),
                    children: [
                      if (_falloHistorial)
                        const ListTile(
                          title: Text('No se pudo actualizar el historial.'),
                        ),
                      if (!_falloHistorial &&
                          !_cargandoHistorial &&
                          _historial.isEmpty)
                        const ListTile(
                          title: Text('Aún no tienes conversaciones.'),
                        ),
                      for (final chat in _historial)
                        Padding(
                          padding: const EdgeInsets.only(bottom: 4),
                          child: ListTile(
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(10),
                            ),
                            selectedTileColor: widget.colorAcento.withValues(
                              alpha: 0.16,
                            ),
                            selected: chat['id'] == _id,
                            enabled: !_ocupado,
                            leading: Icon(
                              Icons.chat_bubble_outline,
                              size: 19,
                              color: chat['id'] == _id
                                  ? colores.secondary
                                  : null,
                            ),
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
                        ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
        body: SafeArea(
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 860),
              child: Column(
                children: [
                  if (_chat != null)
                    Container(
                      margin: const EdgeInsets.fromLTRB(12, 10, 12, 0),
                      padding: const EdgeInsets.symmetric(
                        horizontal: 14,
                        vertical: 6,
                      ),
                      decoration: BoxDecoration(
                        color: esOscuro
                            ? ArsoftColors.navySurface.withValues(alpha: 0.9)
                            : Colors.white.withValues(alpha: 0.92),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: colores.outlineVariant),
                      ),
                      child: Row(
                        children: [
                          Icon(
                            Icons.description_outlined,
                            size: 18,
                            color: colores.secondary,
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  tituloChat(_chat!),
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: tema.textTheme.titleSmall?.copyWith(
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                                Text(
                                  "${_chat!['vehicle_version'] ?? 'Todas las versiones'}",
                                  style: tema.textTheme.bodySmall?.copyWith(
                                    color: colores.secondary,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          PopupMenuButton<String>(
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
                        ? _PantallaBienvenida(
                            enviando: _enviando,
                            sugerencias: _sugerencias
                                .skip(_grupoSugerencias)
                                .take(_sugerenciasPorGrupo),
                            cambiarSugerencias: _hayMasSugerencias && !_ocupado
                                ? () => setState(_cambiarGrupo)
                                : null,
                            alSeleccionarEjemplo: _ocupado
                                ? null
                                : (pregunta) {
                                    _texto.value = TextEditingValue(
                                      text: pregunta,
                                      selection: TextSelection.collapsed(
                                        offset: pregunta.length,
                                      ),
                                    );
                                  },
                          )
                        : ListView.builder(
                            reverse: true,
                            padding: const EdgeInsets.fromLTRB(12, 12, 12, 8),
                            itemCount: _mensajes.length,
                            itemBuilder: (_, i) {
                              final mensaje =
                                  _mensajes[_mensajes.length - 1 - i];
                              final id = mensaje['id'] as int;
                              return Burbuja(
                                mensaje: mensaje,
                                abrirFuente: (fuente) => _abrirPdf(id, fuente),
                                votar: _votando.contains(id) || _ocupado
                                    ? null
                                    : (util) => _votar(mensaje, util),
                                editarValoracion:
                                    _votando.contains(id) || _ocupado
                                    ? null
                                    : () => _editarValoracion(mensaje),
                              );
                            },
                          ),
                  ),
                  if (_enviando && _mensajes.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          SizedBox(
                            width: 14,
                            height: 14,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: colores.secondary,
                            ),
                          ),
                          const SizedBox(width: 8),
                          Text(
                            'Consultando manuales técnicos…',
                            style: tema.textTheme.bodySmall?.copyWith(
                              color: colores.secondary,
                            ),
                          ),
                        ],
                      ),
                    ),
                  Padding(
                    padding: const EdgeInsets.fromLTRB(12, 6, 12, 14),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.end,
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
                              hintText:
                                  'Describe la avería, código o procedimiento…',
                              counterText: '',
                              contentPadding: EdgeInsets.symmetric(
                                horizontal: 16,
                                vertical: 14,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        ValueListenableBuilder(
                          valueListenable: _texto,
                          builder: (_, valor, _) {
                            final deshabilitado =
                                _ocupado ||
                                _falloLectura ||
                                valor.text.trim().isEmpty;
                            return SizedBox(
                              height: 50,
                              width: 50,
                              child: FilledButton(
                                style: FilledButton.styleFrom(
                                  padding: EdgeInsets.zero,
                                  shape: RoundedRectangleBorder(
                                    borderRadius: BorderRadius.circular(12),
                                  ),
                                ),
                                onPressed: deshabilitado ? null : _enviar,
                                child: const Tooltip(
                                  message: 'Enviar pregunta',
                                  child: Icon(Icons.send_rounded),
                                ),
                              ),
                            );
                          },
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

  void _abrirPdf(int mensaje, Datos fuente) {
    final conversacion = _id;
    if (conversacion == null) return;
    final posicion = fuente['position'] as int;
    final codigo = fuente['doc_code'] as String? ?? 'PDF de la fuente';
    final revision = fuente['document_version'] as String?;
    final pagina = fuente['page_start'] as int? ?? 1;
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => VisorPdf(
          titulo: revision == null ? codigo : '$codigo · rev. $revision',
          pagina: pagina > 0 ? pagina : 1,
          caducar: widget.caducar,
          cargar: () =>
              _api.pdfFuente(_sesion, conversacion, mensaje, posicion),
        ),
      ),
    );
  }
}

class _PantallaBienvenida extends StatelessWidget {
  const _PantallaBienvenida({
    required this.enviando,
    required this.sugerencias,
    this.cambiarSugerencias,
    this.alSeleccionarEjemplo,
  });
  final bool enviando;
  final Iterable<String> sugerencias;
  final VoidCallback? cambiarSugerencias;
  final ValueChanged<String>? alSeleccionarEjemplo;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final colores = tema.colorScheme;
    final esOscuro = tema.brightness == Brightness.dark;

    if (enviando) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const LogoAveria(size: 76),
            const SizedBox(height: 20),
            CircularProgressIndicator(color: colores.secondary),
            const SizedBox(height: 14),
            Text(
              'Consultando la documentación técnica…',
              style: tema.textTheme.bodyMedium?.copyWith(
                color: colores.secondary,
              ),
            ),
          ],
        ),
      );
    }

    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const LogoAveria(size: 84, borderRadius: 20),
            const SizedBox(height: 18),
            Text(
              'Bienvenido a AverIA',
              style: tema.textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.w800,
                color: esOscuro ? Colors.white : ArsoftColors.navyDeep,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              'Asistente de diagnóstico y mantenimiento industrial · ARSOFT',
              textAlign: TextAlign.center,
              style: tema.textTheme.bodyMedium?.copyWith(
                color: esOscuro ? Colors.white70 : Colors.black54,
              ),
            ),
            if (sugerencias.isNotEmpty) ...[
              const SizedBox(height: 28),
              Text(
                'PREGUNTAS SUGERIDAS',
                style: tema.textTheme.labelSmall?.copyWith(
                  color: colores.secondary,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 1.2,
                ),
              ),
              const SizedBox(height: 12),
            ],
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 620),
              child: Column(
                children: [
                  for (final ejemplo in sugerencias)
                    Padding(
                      key: ValueKey(ejemplo),
                      padding: const EdgeInsets.only(bottom: 8),
                      child: InkWell(
                        onTap: alSeleccionarEjemplo == null
                            ? null
                            : () => alSeleccionarEjemplo!(ejemplo),
                        borderRadius: BorderRadius.circular(12),
                        child: Container(
                          width: double.infinity,
                          padding: const EdgeInsets.all(14),
                          decoration: BoxDecoration(
                            color: esOscuro
                                ? Colors.white.withValues(alpha: 0.06)
                                : Colors.white.withValues(alpha: 0.92),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(
                              color: esOscuro
                                  ? Colors.white.withValues(alpha: 0.12)
                                  : Colors.black12,
                              width: 1,
                            ),
                          ),
                          child: Row(
                            children: [
                              Icon(
                                Icons.bolt_rounded,
                                size: 18,
                                color: colores.secondary,
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Text(
                                  ejemplo,
                                  style: tema.textTheme.bodyMedium?.copyWith(
                                    fontWeight: FontWeight.w500,
                                    color: esOscuro
                                        ? Colors.white
                                        : ArsoftColors.navyDeep,
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                              Icon(
                                Icons.arrow_forward_rounded,
                                size: 16,
                                color: colores.secondary.withValues(alpha: 0.7),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  if (cambiarSugerencias != null)
                    TextButton.icon(
                      onPressed: cambiarSugerencias,
                      icon: const Icon(Icons.refresh),
                      label: const Text('Ver otras preguntas'),
                    ),
                ],
              ),
            ),
          ],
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
      ],
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Cancelar'),
      ),
      FilledButton(
        onPressed: () => Navigator.pop(context, _version),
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
