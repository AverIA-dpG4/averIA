import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import 'api.dart';
import 'interface.dart';
import 'visor_pdf.dart';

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

  void _abrirPdf(Datos pdf) {
    final id = pdf['file_id'] as String;
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => VisorPdf(
          titulo: pdf['name'] as String,
          caducar: widget.caducar,
          cargar: () => widget.api.pdfGestionado(widget.sesion, id),
        ),
      ),
    );
  }

  Future<void> _borrar(Datos pdf) async {
    final confirmar = await confirmarAccion(
      context,
      'Eliminar PDF',
      'Se retirará ${pdf['name']} del índice de consulta.',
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
            title: Text(pdf['name'] as String),
            subtitle: Text('${pdf['chunk_count']} fragmentos'),
            onTap: _cargando ? null : () => _abrirPdf(pdf),
            trailing: PopupMenuButton<VoidCallback>(
              tooltip: 'Opciones del PDF',
              enabled: !_cargando,
              itemBuilder: (_) => [
                PopupMenuItem(
                  value: () => _abrirPdf(pdf),
                  child: const Text('Abrir PDF'),
                ),
                PopupMenuItem(
                  value: () => _subir(pdf),
                  child: const Text('Sustituir PDF'),
                ),
                PopupMenuItem(
                  value: () => _borrar(pdf),
                  child: const Text('Eliminar PDF'),
                ),
              ],
              onSelected: (accion) => accion(),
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
                          if (dato['is_deleted'] == true)
                            'Eliminada'
                          else if (dato['is_archived'] == true)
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
