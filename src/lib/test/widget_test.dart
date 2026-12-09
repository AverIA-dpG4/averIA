import 'dart:convert';
import 'dart:io';

import 'package:averia_app/admin.dart';
import 'package:averia_app/api.dart';
import 'package:averia_app/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:pdfrx/pdfrx.dart';

void main() {
  testWidgets('El acceso y registro caben en un móvil con teclado', (
    tester,
  ) async {
    _pantallaMovil(tester);
    await tester.pumpWidget(const AveriaApp());
    expect(find.bySemanticsLabel('AverIA'), findsOneWidget);
    expect(find.text('Email corporativo'), findsOneWidget);
    expect(find.text('Contraseña'), findsOneWidget);
    expect(find.text('Iniciar sesión'), findsOneWidget);
    final registro = find.text('¿No tienes cuenta? Registrarme');
    await tester.ensureVisible(registro);
    await tester.tap(registro);
    await tester.pump();
    expect(find.text('Crear cuenta'), findsOneWidget);
    expect(find.text('Repite la contraseña'), findsOneWidget);
    tester.view.viewInsets = const FakeViewPadding(bottom: 290);
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Crear cuenta'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  testWidgets('Rota preguntas y muestra Markdown y la revisión citada', (
    tester,
  ) async {
    _pantallaMovil(tester);
    const chat = {'id': 4, 'title': null};
    final pdf = _contenidoPdf();
    var chatCreado = false;
    var pdfSolicitado = false;
    final api = AveriaApi(
      destino: Uri.https('averia.test'),
      cliente: () => MockClient((peticion) async {
        if (peticion.url.path != '/api/login') {
          expect(peticion.headers['authorization'], 'Bearer token-de-prueba');
        }
        final destino = '${peticion.method} ${peticion.url.path}';
        final Object datos;
        switch (destino) {
          case 'POST /api/login':
            expect(jsonDecode(peticion.body)['email'], 'taller@example.com');
            datos = {
              'token': 'token-de-prueba',
              'user': {
                'id': 1,
                'name': 'Ana',
                'email': 'taller@example.com',
                'role': 'technician',
              },
            };
          case 'GET /api/conversations':
            datos = chatCreado ? [chat] : [];
          case 'POST /api/conversations':
            chatCreado = true;
            datos = chat;
          case 'POST /api/conversations/4/messages':
            expect(
              jsonDecode(peticion.body)['content'],
              '¿Qué indica HTM-0142?',
            );
            datos = {
              'user_message': {
                'id': 10,
                'sender': 'user',
                'content': '¿Qué indica HTM-0142?',
              },
              'assistant_message': {
                'id': 11,
                'sender': 'assistant',
                'content': 'Consulta la **entrada de diagnóstico**.',
                'sources': [
                  {
                    'doc_code': 'DOC-5',
                    'document_version': '3.0',
                    'page_start': 7,
                    'excerpt': 'Entrada de diagnóstico',
                    'position': 1,
                  },
                ],
              },
            };
          case 'GET /api/conversations/4/messages/11/sources/1/pdf':
            expect(peticion.headers['accept'], 'application/pdf');
            expect(peticion.headers['authorization'], 'Bearer token-de-prueba');
            pdfSolicitado = true;
            return _respuestaPdf(pdf);
          default:
            return http.Response('Error en la prueba: $destino', 404);
        }
        return http.Response(
          jsonEncode(datos),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }),
    );
    await tester.pumpWidget(AveriaApp(api: api));
    await tester.enterText(
      find.byType(TextFormField).at(0),
      'taller@example.com',
    );
    await tester.enterText(
      find.byType(TextFormField).at(1),
      'contrasena-prueba',
    );
    await tester.tap(find.text('Iniciar sesión'));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Administración'), findsNothing);
    expect(find.byTooltip('Enviar pregunta'), findsOneWidget);

    final banco = jsonDecode(
      await rootBundle.loadString('assets/sugerencias.json'),
    ) as List;
    Set<String> visibles() => banco
        .cast<String>()
        .where(
          (pregunta) => find.byKey(ValueKey(pregunta)).evaluate().isNotEmpty,
        )
        .toSet();
    final primerGrupo = visibles();
    expect(primerGrupo, hasLength(4));
    final otras = find.text('Ver otras preguntas');
    await tester.ensureVisible(otras);
    await tester.pumpAndSettle();
    await tester.tap(otras);
    await tester.pumpAndSettle();
    final segundoGrupo = visibles();
    expect(segundoGrupo, hasLength(4));
    expect(primerGrupo.intersection(segundoGrupo), isEmpty);

    final ejemplo = segundoGrupo.first;
    await tester.ensureVisible(find.text(ejemplo));
    await tester.pumpAndSettle();
    await tester.tap(find.text(ejemplo));
    await tester.pump();
    expect(
      tester.widget<TextField>(find.byType(TextField)).controller!.text,
      ejemplo,
    );
    expect(chatCreado, isFalse);

    await tester.enterText(find.byType(TextField), '¿Qué indica HTM-0142?');
    await tester.pump();
    await tester.tap(find.byTooltip('Enviar pregunta'));
    await tester.pumpAndSettle();
    final respuesta = find.byWidgetPredicate(
      (widget) =>
          widget is SelectableText &&
          widget.textSpan?.toPlainText() ==
              'Consulta la entrada de diagnóstico.',
    );
    expect(respuesta, findsOneWidget);
    final texto = tester.widget<SelectableText>(respuesta).textSpan!;
    var negrita = false;
    texto.visitChildren((span) {
      if (span is TextSpan && span.text == 'entrada de diagnóstico') {
        negrita = span.style?.fontWeight == FontWeight.bold;
      }
      return true;
    });
    expect(negrita, isTrue);

    await tester.tap(find.text('Fuentes técnicas (1)'));
    await tester.pumpAndSettle();
    expect(find.text('[1] DOC-5 · rev. 3.0 · p. 7'), findsOneWidget);
    expect(find.text('Entrada de diagnóstico'), findsOneWidget);
    await _prepararMotorPdf(tester);
    await tester.runAsync(() async {
      final documento = await PdfDocument.openData(pdf);
      try {
        final imagen = await documento.pages[6].render(width: 128, height: 128);
        expect(imagen, isNotNull);
        imagen?.dispose();
      } finally {
        await documento.dispose();
      }
    });
    final abrir = find.text('Abrir PDF');
    await tester.ensureVisible(abrir);
    await tester.pumpAndSettle();
    await tester.tap(abrir);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(pdfSolicitado, isTrue);
    expect(
      tester.widget<PdfViewer>(find.byType(PdfViewer)).initialPageNumber,
      7,
    );
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump();
  });

  testWidgets('Un administrador abre un PDF añadido desde sus opciones', (
    tester,
  ) async {
    _pantallaMovil(tester);
    const id = 'dfef5579-7994-4690-bf0f-7681b810096e';
    final pdf = _contenidoPdf();
    final api = AveriaApi(
      destino: Uri.https('averia.test'),
      cliente: () => MockClient((peticion) async {
        expect(peticion.headers['authorization'], 'Bearer admin');
        if (peticion.url.path == '/api/admin/documents') {
          return http.Response(
            jsonEncode([
              {'file_id': id, 'name': 'Manual añadido.pdf', 'chunk_count': 3},
            ]),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }
        expect(peticion.method, 'GET');
        expect(peticion.url.path, '/api/admin/documents/$id/pdf');
        expect(peticion.headers['accept'], 'application/pdf');
        return _respuestaPdf(pdf);
      }),
    );
    await _prepararMotorPdf(tester);
    await tester.pumpWidget(
      MaterialApp(
        home: Administracion(
          api: api,
          sesion: Sesion('admin', {'role': 'admin'}, Uri.https('averia.test')),
          caducar: () => fail('La sesión de administrador sigue activa.'),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Manual añadido.pdf'), findsOneWidget);
    await tester.tap(find.byTooltip('Opciones del PDF'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Abrir PDF'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.widgetWithText(AppBar, 'Manual añadido.pdf'), findsOneWidget);
    expect(
      tester.widget<PdfViewer>(find.byType(PdfViewer)).initialPageNumber,
      1,
    );
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump();
  });
}

Uint8List _contenidoPdf() => File(
  '../../data/raw/ThermoDrive_HTM240_Alumnos_PDF/'
  'HTM240_Documentacion_Completa_Alumnos.pdf',
).readAsBytesSync();

http.Response _respuestaPdf(Uint8List pdf) =>
    http.Response.bytes(pdf, 200, headers: {'content-type': 'application/pdf'});

Future<void> _prepararMotorPdf(WidgetTester tester) async {
  final temporal = Directory.systemTemp.createTempSync('averia-pdf-');
  const rutas = MethodChannel('plugins.flutter.io/path_provider');
  final messenger = tester.binding.defaultBinaryMessenger;
  messenger.setMockMethodCallHandler(
    rutas,
    (llamada) async =>
        llamada.method == 'getTemporaryDirectory' ? temporal.path : null,
  );
  addTearDown(() {
    messenger.setMockMethodCallHandler(rutas, null);
    temporal.deleteSync(recursive: true);
  });
  await tester.runAsync(pdfrxFlutterInitialize);
}

void _pantallaMovil(WidgetTester tester) {
  tester.view.devicePixelRatio = 1;
  tester.view.physicalSize = const Size(390, 720);
  tester.platformDispatcher.textScaleFactorTestValue = 1.3;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  addTearDown(tester.view.resetViewInsets);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
}
