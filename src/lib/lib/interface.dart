import 'package:flutter/material.dart';
import 'package:flutter_markdown_plus/flutter_markdown_plus.dart';

import 'api.dart';
import 'branding.dart';

String tituloChat(Datos chat) =>
    chat['title'] as String? ?? 'Nueva conversación';

class Burbuja extends StatelessWidget {
  const Burbuja({
    super.key,
    required this.mensaje,
    this.votar,
    this.editarValoracion,
    this.abrirFuente,
  });
  final Datos mensaje;
  final ValueChanged<bool>? votar;
  final VoidCallback? editarValoracion;
  final ValueChanged<Datos>? abrirFuente;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final esOscuro = tema.brightness == Brightness.dark;
    final delUsuario = mensaje['sender'] == 'user';
    final contenido = mensaje['content'] as String;
    final fuentes = (mensaje['sources'] as List?)?.cast<Datos>() ?? [];
    final fondoFuentes = tema.colorScheme.surface.withValues(alpha: 0.55);
    final bordeFuentes = RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(10),
      side: BorderSide(color: tema.colorScheme.outlineVariant),
    );

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Align(
        alignment: delUsuario ? Alignment.centerRight : Alignment.centerLeft,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 680),
          child: Container(
            decoration: BoxDecoration(
              color: delUsuario
                  ? (esOscuro ? const Color(0xFF0D3D7A) : ArsoftColors.navyDeep)
                  : tema.colorScheme.surfaceContainer,
              borderRadius: BorderRadius.only(
                topLeft: const Radius.circular(16),
                topRight: const Radius.circular(16),
                bottomLeft: Radius.circular(delUsuario ? 16 : 4),
                bottomRight: Radius.circular(delUsuario ? 4 : 16),
              ),
              border: Border.all(
                color: delUsuario
                    ? ArsoftColors.electricBlue.withValues(alpha: 0.6)
                    : tema.colorScheme.outlineVariant,
                width: 1,
              ),
            ),
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    if (!delUsuario) ...[
                      const LogoAveria(size: 22, borderRadius: 6),
                      const SizedBox(width: 8),
                    ],
                    Text(
                      delUsuario ? 'Tú' : 'AverIA',
                      style: tema.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                        color: delUsuario
                            ? Colors.white.withValues(alpha: 0.9)
                            : tema.colorScheme.secondary,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                if (delUsuario)
                  SelectableText(
                    contenido,
                    style: tema.textTheme.bodyMedium?.copyWith(
                      height: 1.45,
                      color: Colors.white,
                    ),
                  )
                else
                  MarkdownBody(
                    data: contenido,
                    selectable: true,
                    styleSheet: MarkdownStyleSheet(
                      p: tema.textTheme.bodyMedium?.copyWith(height: 1.45),
                    ),
                    imageBuilder: (_, _, alt) => Text(alt ?? ''),
                  ),
                if (mensaje['error'] case final String error) ...[
                  const SizedBox(height: 8),
                  Text(error, style: TextStyle(color: tema.colorScheme.error)),
                ],
                if (fuentes.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  ExpansionTile(
                    backgroundColor: fondoFuentes,
                    collapsedBackgroundColor: fondoFuentes,
                    shape: bordeFuentes,
                    collapsedShape: bordeFuentes,
                    tilePadding: const EdgeInsets.symmetric(horizontal: 12),
                    childrenPadding: const EdgeInsets.fromLTRB(12, 0, 12, 12),
                    leading: Icon(
                      Icons.menu_book_rounded,
                      size: 18,
                      color: tema.colorScheme.secondary,
                    ),
                    title: Text(
                      'Fuentes técnicas (${fuentes.length})',
                      style: tema.textTheme.labelLarge?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    children: [
                      for (final (i, fuente) in fuentes.indexed)
                        Container(
                          margin: const EdgeInsets.only(top: 8),
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: tema.colorScheme.surfaceContainer,
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(
                              color: tema.colorScheme.outlineVariant,
                            ),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Text(
                                _cita(i + 1, fuente),
                                style: tema.textTheme.labelMedium?.copyWith(
                                  color: tema.colorScheme.secondary,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              const SizedBox(height: 4),
                              SelectableText(
                                fuente['excerpt'] as String? ?? '',
                                style: tema.textTheme.bodySmall,
                              ),
                              if (abrirFuente != null &&
                                  fuente['position'] is int)
                                Align(
                                  alignment: AlignmentDirectional.centerStart,
                                  child: TextButton.icon(
                                    onPressed: () => abrirFuente!(fuente),
                                    icon: const Icon(
                                      Icons.picture_as_pdf_outlined,
                                    ),
                                    label: const Text('Abrir PDF'),
                                  ),
                                ),
                            ],
                          ),
                        ),
                    ],
                  ),
                ],
                if (!delUsuario &&
                    (votar != null || editarValoracion != null)) ...[
                  const SizedBox(height: 6),
                  Wrap(
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        tooltip: 'Respuesta útil',
                        isSelected: mensaje['is_useful'] == true,
                        selectedIcon: Icon(
                          Icons.thumb_up,
                          size: 18,
                          color: tema.colorScheme.secondary,
                        ),
                        icon: const Icon(Icons.thumb_up_outlined, size: 18),
                        onPressed: votar == null ? null : () => votar!(true),
                      ),
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        tooltip: 'Respuesta poco útil',
                        isSelected: mensaje['is_useful'] == false,
                        selectedIcon: Icon(
                          Icons.thumb_down,
                          size: 18,
                          color: tema.colorScheme.error,
                        ),
                        icon: const Icon(Icons.thumb_down_outlined, size: 18),
                        onPressed: votar == null ? null : () => votar!(false),
                      ),
                      if (editarValoracion != null)
                        IconButton(
                          visualDensity: VisualDensity.compact,
                          tooltip: mensaje['is_useful'] is bool
                              ? 'Editar valoración'
                              : 'Añadir valoración con comentario',
                          icon: Icon(
                            mensaje['comment'] == null
                                ? Icons.mode_comment_outlined
                                : Icons.mode_comment,
                            size: 18,
                          ),
                          onPressed: editarValoracion,
                        ),
                    ],
                  ),
                ],
              ],
            ),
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

class EditorValoracion extends StatefulWidget {
  const EditorValoracion({
    super.key,
    required this.util,
    required this.comentario,
  });

  final bool? util;
  final String? comentario;

  @override
  State<EditorValoracion> createState() => _EditorValoracionState();
}

class _EditorValoracionState extends State<EditorValoracion> {
  late bool? _util = widget.util;
  late final _comentario = TextEditingController(text: widget.comentario);

  @override
  void dispose() {
    _comentario.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Valorar respuesta'),
    scrollable: true,
    content: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 8,
          children: [
            ChoiceChip(
              label: const Text('Útil'),
              selected: _util == true,
              onSelected: (_) => setState(() => _util = true),
            ),
            ChoiceChip(
              label: const Text('No útil'),
              selected: _util == false,
              onSelected: (_) => setState(() => _util = false),
            ),
          ],
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _comentario,
          minLines: 2,
          maxLines: 4,
          maxLength: 1000,
          onChanged: (_) => setState(() {}),
          decoration: const InputDecoration(labelText: 'Comentario opcional'),
        ),
      ],
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.of(context).pop(),
        child: const Text('Cancelar'),
      ),
      FilledButton(
        onPressed: _util == null || _comentario.text.trim().runes.length > 1000
            ? null
            : () {
                final comentario = _comentario.text.trim();
                Navigator.of(context).pop((
                  util: _util!,
                  comentario: comentario.isEmpty ? null : comentario,
                ));
              },
        child: const Text('Guardar valoración'),
      ),
    ],
  );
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
