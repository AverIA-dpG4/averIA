import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:pdfrx/pdfrx.dart';

import 'api.dart';

class VisorPdf extends StatefulWidget {
  const VisorPdf({
    super.key,
    required this.titulo,
    required this.caducar,
    this.pagina = 1,
    required this.cargar,
  });

  final String titulo;
  final VoidCallback caducar;
  final int pagina;
  final Future<Uint8List> Function() cargar;

  @override
  State<VisorPdf> createState() => _VisorPdfState();
}

class _VisorPdfState extends State<VisorPdf> {
  late Future<Uint8List> _pdf = _cargar();

  Future<Uint8List> _cargar() async {
    try {
      return await widget.cargar();
    } on ErrorApi catch (error) {
      if (mounted && error.codigo == 401) widget.caducar();
      rethrow;
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(widget.titulo, maxLines: 1, overflow: TextOverflow.ellipsis),
    ),
    body: FutureBuilder<Uint8List>(
      future: _pdf,
      builder: (context, estado) {
        if (estado.hasError) {
          final error = estado.error;
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    error is ErrorApi
                        ? error.mensaje
                        : 'No se pudo cargar el PDF.',
                    textAlign: TextAlign.center,
                  ),
                  if (error is ErrorApi && error.codigo != 404)
                    TextButton(
                      onPressed: () => setState(() => _pdf = _cargar()),
                      child: const Text('Volver a intentar'),
                    ),
                ],
              ),
            ),
          );
        }
        final pdf = estado.data;
        if (pdf == null) {
          return const Center(child: CircularProgressIndicator());
        }
        return PdfViewer(
          PdfDocumentRefData(
            pdf,
            sourceName: widget.titulo,
            key: PdfDocumentRefKey(widget.titulo, [pdf]),
          ),
          initialPageNumber: widget.pagina,
          params: PdfViewerParams(
            errorBannerBuilder: (_, _, _, _) =>
                const Center(child: Text('No se pudo abrir el PDF.')),
          ),
        );
      },
    ),
  );
}
