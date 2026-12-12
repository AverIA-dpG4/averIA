import 'dart:convert';

import 'package:averia_app/api.dart';
import 'package:averia_app/chat.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  testWidgets('Edita y restaura una única valoración con comentario opcional', (
    tester,
  ) async {
    final destino = Uri.https('averia.test');
    final sesion = Sesion('token', {'role': 'technician'}, destino);
    final peticiones = <Datos>[];
    Datos valoracion = {};
    final api = AveriaApi(
      destino: destino,
      cliente: () => MockClient((peticion) async {
        expect(peticion.headers['authorization'], 'Bearer token');
        Object datos;
        switch ('${peticion.method} ${peticion.url.path}') {
          case 'GET /api/conversations':
            datos = [
              {'id': 4, 'title': 'Consulta de prueba'},
            ];
          case 'GET /api/conversations/4/messages':
            datos = [
              {
                'id': 11,
                'sender': 'assistant',
                'content': 'Respuesta de prueba',
                ...valoracion,
              },
            ];
          case 'PUT /api/messages/11/feedback':
            valoracion = jsonDecode(peticion.body) as Datos;
            peticiones.add(valoracion);
            return http.Response('', 204);
          default:
            return http.Response('{}', 404);
        }
        return http.Response(
          jsonEncode(datos),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ChatScreen(
          api: api,
          sesion: sesion,
          colorAcento: Colors.blue,
          caducar: () {},
          abrirAjustes: (_) {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    Future<void> abrirHistorial() async {
      tester.state<ScaffoldState>(find.byType(Scaffold)).openDrawer();
      await tester.pumpAndSettle();
      await tester.tap(
        find.descendant(
          of: find.byType(Drawer),
          matching: find.text('Consulta de prueba'),
        ),
      );
      await tester.pumpAndSettle();
    }

    Future<void> abrirEditor(String tooltip) async {
      await tester.tap(find.byTooltip(tooltip));
      await tester.pumpAndSettle();
    }

    final comentario = find.widgetWithText(TextField, 'Comentario opcional');
    final guardar = find.widgetWithText(FilledButton, 'Guardar valoración');
    await abrirHistorial();
    await abrirEditor('Añadir valoración con comentario');
    expect(tester.widget<FilledButton>(guardar).onPressed, isNull);
    await tester.tap(find.text('Útil'));
    await tester.enterText(comentario, '  Referencia clara.  ');
    await tester.tap(guardar);
    await tester.pumpAndSettle();
    expect(peticiones, [
      {'is_useful': true, 'comment': 'Referencia clara.'},
    ]);
    expect(
      tester
          .widget<IconButton>(
            find.byWidgetPredicate(
              (widget) =>
                  widget is IconButton && widget.tooltip == 'Respuesta útil',
            ),
          )
          .isSelected,
      isTrue,
    );

    await abrirHistorial();
    await abrirEditor('Editar valoración');
    expect(
      tester.widget<TextField>(comentario).controller!.text,
      'Referencia clara.',
    );
    expect(
      tester
          .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'Útil'))
          .selected,
      isTrue,
    );
    await tester.tap(find.text('Cancelar'));
    await tester.pumpAndSettle();

    await tester.tap(find.byTooltip('Respuesta poco útil'));
    await tester.pumpAndSettle();
    expect(peticiones.last, {
      'is_useful': false,
      'comment': 'Referencia clara.',
    });

    await abrirEditor('Editar valoración');
    expect(
      tester
          .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'No útil'))
          .selected,
      isTrue,
    );
    await tester.enterText(comentario, '');
    await tester.tap(guardar);
    await tester.pumpAndSettle();
    expect(peticiones.last, {'is_useful': false, 'comment': null});
    expect(peticiones, hasLength(3));
  });
}
