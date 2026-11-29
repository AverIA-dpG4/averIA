import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import 'api.dart';
import 'interface.dart';

class Administracion extends StatefulWidget {
  const Administracion({
    super.key,
    required this.api,
    required this.sesion,
    required this.caducar,
  });
  final AveriaApi api;
  final Sesion sesion;
  final VoidCallback caducar;

  @override
  State<Administracion> createState() => _AdministracionState();
}

class _AdministracionState extends State<Administracion> {
  List<Datos> _pdfs = [];
  bool _cargando = true;
  String? _aviso;

  @override
  void initState() {
    super.initState();
    _actualizar();
  }

  Future<void> _actualizar([Future<void> Function()? operacion]) async {
    setState(() {
      _cargando = true;
      _aviso = null;
    });
    try {
      if (operacion != null) await operacion();
      final pdfs = await widget.api.documentos(widget.sesion);
      if (mounted) setState(() => _pdfs = pdfs);
    } on ErrorApi catch (e) {
      if (!mounted) return;
      if (e.codigo == 401) {
        widget.caducar();
      } else {
        setState(() => _aviso = e.mensaje);
      }
    } finally {
      if (mounted) setState(() => _cargando = false);
    }
  }

  Future<void> _subir([Datos? existente]) async {
    setState(() {
      _cargando = true;
      _aviso = null;
    });
    try {
      final seleccion = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['pdf'],
      );
      if (!mounted) return;
      if (seleccion == null) {
        setState(() => _cargando = false);
        return;
      }
      final ruta = seleccion.files.single.path;
      if (ruta == null) {
        setState(() {
          _cargando = false;
          _aviso = 'No se pudo acceder al archivo seleccionado.';
        });
        return;
      }
      await _actualizar(
        () => widget.api.guardarPdf(
          widget.sesion,
          File(ruta),
          existente?['file_id'] as String?,
        ),
      );
    } on Exception {
      if (mounted) {
        setState(() {
          _aviso = 'No se pudo abrir el selector de archivos.';
          _cargando = false;
        });
      }
    }
  }

  Future<void> _borrar(Datos pdf) async {
    final confirmar = await confirmarAccion(
      context,
      'Eliminar PDF',
      'Se retirará ${pdf['nombre']} del índice de consulta.',
      'Eliminar PDF',
    );
    if (confirmar && mounted) {
      await _actualizar(
        () => widget.api.borrarPdf(widget.sesion, pdf['file_id'] as String),
      );
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('Documentos'),
      actions: [
        IconButton(
          tooltip: 'Auditoría de conversaciones',
          icon: const Icon(Icons.manage_search),
          onPressed: () => Navigator.of(context).push(
            MaterialPageRoute<void>(
              builder: (_) => Auditoria(
                api: widget.api,
                sesion: widget.sesion,
                caducar: widget.caducar,
              ),
            ),
          ),
        ),
        IconButton(
          tooltip: 'Actualizar documentos',
          icon: const Icon(Icons.refresh),
          onPressed: _cargando ? null : _actualizar,
        ),
      ],
    ),
    body: ListView(
      padding: const EdgeInsets.all(16),
      children: [
        if (_cargando) const LinearProgressIndicator(),
        if (_aviso != null)
          ListTile(
            leading: const Icon(Icons.info_outline),
            title: Semantics(liveRegion: true, child: Text(_aviso!)),
          ),
        Align(
          alignment: Alignment.centerLeft,
          child: FilledButton.icon(
            onPressed: _cargando ? null : _subir,
            icon: const Icon(Icons.upload_file),
            label: const Text('Añadir PDF'),
          ),
        ),
        if (_pdfs.isEmpty && !_cargando && _aviso == null)
          const ListTile(title: Text('Aún no hay PDFs añadidos.')),
        for (final pdf in _pdfs)
          ListTile(
            leading: const Icon(Icons.picture_as_pdf_outlined),
            title: Text(pdf['nombre'] as String),
            subtitle: Text('${pdf['chunks']} fragmentos'),
            trailing: PopupMenuButton<String>(
              tooltip: 'Opciones del PDF',
              enabled: !_cargando,
              itemBuilder: (_) => const [
                PopupMenuItem(value: 'sustituir', child: Text('Sustituir PDF')),
                PopupMenuItem(value: 'eliminar', child: Text('Eliminar PDF')),
              ],
              onSelected: (accion) =>
                  accion == 'sustituir' ? _subir(pdf) : _borrar(pdf),
            ),
          ),
      ],
    ),
  );
}

class Auditoria extends StatefulWidget {
  const Auditoria({
    super.key,
    required this.api,
    required this.sesion,
    required this.caducar,
    this.chat,
  });
  final AveriaApi api;
  final Sesion sesion;
  final VoidCallback caducar;
  final Datos? chat;

  @override
  State<Auditoria> createState() => _AuditoriaState();
}

class _AuditoriaState extends State<Auditoria> {
  List<Datos>? _datos;
  String? _error;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    setState(() {
      _datos = null;
      _error = null;
    });
    try {
      final id = widget.chat?['id'] as int?;
      final datos = id == null
          ? await widget.api.conversaciones(widget.sesion, auditoria: true)
          : await widget.api.mensajes(widget.sesion, id, auditoria: true);
      if (mounted) setState(() => _datos = datos);
    } on ErrorApi catch (e) {
      if (!mounted) return;
      if (e.codigo == 401) {
        widget.caducar();
      } else {
        setState(() => _error = e.mensaje);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final datos = _datos;
    final lista = widget.chat == null;
    return Scaffold(
      appBar: AppBar(
        title: Text(lista ? 'Auditoría' : tituloChat(widget.chat!)),
      ),
      body: _error != null
          ? Center(
              child: TextButton(
                onPressed: _cargar,
                child: Text('$_error Reintentar.'),
              ),
            )
          : datos == null
          ? const Center(child: CircularProgressIndicator())
          : datos.isEmpty
          ? const Center(child: Text('No hay registros.'))
          : ListView(
              padding: const EdgeInsets.all(12),
              children: [
                for (final dato in datos)
                  if (lista)
                    ListTile(
                      title: Text(tituloChat(dato)),
                      subtitle: Text(
                        [
                          if (dato['email'] case final String email) email,
                          if (dato['borrado'] == 1 || dato['borrado'] == true)
                            'Eliminada'
                          else if (dato['archivada'] == 1 ||
                              dato['archivada'] == true)
                            'Archivada',
                        ].join(' · '),
                      ),
                      trailing: const Icon(Icons.chevron_right),
                      onTap: () => Navigator.of(context).push(
                        MaterialPageRoute<void>(
                          builder: (_) => Auditoria(
                            api: widget.api,
                            sesion: widget.sesion,
                            caducar: widget.caducar,
                            chat: dato,
                          ),
                        ),
                      ),
                    )
                  else
                    Burbuja(mensaje: dato),
              ],
            ),
    );
  }
}
