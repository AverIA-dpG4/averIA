import 'package:flutter/material.dart';

import 'api.dart';

String tituloChat(Datos chat) =>
    chat['titulo'] as String? ?? 'Nueva conversación';

class Burbuja extends StatelessWidget {
  const Burbuja({super.key, required this.mensaje, this.votar});
  final Datos mensaje;
  final ValueChanged<bool>? votar;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final delUsuario = mensaje['rol'] == 'usuario';
    final fuentes = (mensaje['fuentes'] as List?)?.cast<Datos>() ?? [];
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
              SelectableText(mensaje['contenido'] as String),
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
                            Text(
                              '[${i + 1}] ${fuente['doc_code'] ?? 'Manual'} ${_pagina(fuente)}',
                            ),
                            SelectableText(fuente['texto'] as String? ?? ''),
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
                      isSelected: mensaje['util'] == true,
                      selectedIcon: const Icon(Icons.thumb_up),
                      icon: const Icon(Icons.thumb_up_outlined),
                      onPressed: () => votar!(true),
                    ),
                    IconButton(
                      tooltip: 'Respuesta poco útil',
                      isSelected: mensaje['util'] == false,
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

  String _pagina(Datos fuente) {
    final inicio = fuente['pagina'];
    final fin = fuente['pagina_fin'];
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
