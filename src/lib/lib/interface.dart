import 'package:flutter/material.dart';

import 'api.dart';

String tituloChat(Datos chat) =>
    chat['title'] as String? ?? 'Nueva conversación';

class Burbuja extends StatelessWidget {
  const Burbuja({super.key, required this.mensaje, this.votar});
  final Datos mensaje;
  final ValueChanged<bool>? votar;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final delUsuario = mensaje['sender'] == 'user';
    final fuentes = (mensaje['sources'] as List?)?.cast<Datos>() ?? [];
    return Align(
      alignment: delUsuario ? Alignment.centerRight : Alignment.centerLeft,
      child: Card(
        color: delUsuario
            ? tema.colorScheme.primaryContainer
            : tema.colorScheme.surfaceContainer,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                delUsuario ? 'Tú' : 'AverIA',
                style: tema.textTheme.labelLarge,
              ),
              const SizedBox(height: 6),
              SelectableText(mensaje['content'] as String),
              if (mensaje['error'] case final String error)
                Text(error, style: TextStyle(color: tema.colorScheme.error)),
              if (fuentes.isNotEmpty)
                ExpansionTile(
                  tilePadding: EdgeInsets.zero,
                  title: Text('Fuentes (${fuentes.length})'),
                  children: [
                    for (final (i, fuente) in fuentes.indexed)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 12),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Text(_cita(i + 1, fuente)),
                            SelectableText(fuente['excerpt'] as String? ?? ''),
                          ],
                        ),
                      ),
                  ],
                ),
              if (!delUsuario && votar != null)
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    IconButton(
                      tooltip: 'Respuesta útil',
                      isSelected: mensaje['is_useful'] == true,
                      selectedIcon: const Icon(Icons.thumb_up),
                      icon: const Icon(Icons.thumb_up_outlined),
                      onPressed: () => votar!(true),
                    ),
                    IconButton(
                      tooltip: 'Respuesta poco útil',
                      isSelected: mensaje['is_useful'] == false,
                      selectedIcon: const Icon(Icons.thumb_down),
                      icon: const Icon(Icons.thumb_down_outlined),
                      onPressed: () => votar!(false),
                    ),
                  ],
                ),
            ],
          ),
        ),
      ),
    );
  }

  String _cita(int posicion, Datos fuente) {
    final codigo = fuente['doc_code'] ?? 'Manual';
    final version = fuente['document_version'];
    final revision = version is String ? ' · rev. $version' : '';
    final pagina = _pagina(fuente);
    return '[$posicion] $codigo$revision${pagina.isEmpty ? '' : ' $pagina'}';
  }

  String _pagina(Datos fuente) {
    final inicio = fuente['page_start'];
    final fin = fuente['page_end'];
    if (inicio == null) return '';
    return fin != null && fin != inicio ? '· pp. $inicio–$fin' : '· p. $inicio';
  }
}

Future<bool> confirmarAccion(
  BuildContext context,
  String titulo,
  String detalle,
  String accion,
) async =>
    await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(titulo),
        content: Text(detalle),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: Text(accion),
          ),
        ],
      ),
    ) ??
    false;
