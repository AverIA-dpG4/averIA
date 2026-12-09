import 'dart:convert';

import 'package:averia_app/api.dart';
import 'package:averia_app/chat.dart';
import 'package:averia_app/main.dart';
import 'package:averia_app/servidor.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences_platform_interface/in_memory_shared_preferences_async.dart';
import 'package:shared_preferences_platform_interface/shared_preferences_async_platform_interface.dart';

void main() {
  testWidgets('La URL se puede cambiar antes de iniciar sesión', (
    tester,
  ) async {
    await tester.pumpWidget(const AveriaApp());
    final ajuste = find.text('URL del servidor');
    await tester.ensureVisible(ajuste);
    await tester.tap(ajuste);
    await tester.pumpAndSettle();
    expect(find.widgetWithText(TextField, 'URL del servidor'), findsOneWidget);
  });

  test(
    'Una sesión de un servidor se rechaza antes de contactar con otro',
    () async {
      final origen = AveriaApi(
        destino: Uri.parse('https://origen.example:8443/taller'),
        cliente: () => MockClient(
          (_) async => http.Response(
            jsonEncode({
              'token': 'sesion-de-origen',
              'user': {
                'id': 1,
                'name': 'Técnico',
                'email': 'prueba@example.com',
                'role': 'technician',
              },
            }),
            200,
          ),
        ),
      );
      final sesion = await origen.entrar('prueba@example.com', 'prueba');
      final otro = AveriaApi(
        destino: Uri.parse('https://origen.example:8443/otro'),
        cliente: () => MockClient((_) async => http.Response('[]', 200)),
      );
      await expectLater(otro.conversaciones(sesion), throwsA(isA<ErrorApi>()));
    },
  );

  test(
    'Un servicio HTTPS distinto de AverIA devuelve un error de acceso',
    () async {
      final api = AveriaApi(
        destino: Uri.parse('https://otro-servicio.example'),
        cliente: () =>
            MockClient((_) async => http.Response('{"status":"ok"}', 200)),
      );
      await expectLater(
        api.entrar('prueba@example.com', 'prueba'),
        throwsA(isA<ErrorApi>()),
      );
    },
  );

  test('Normaliza un dominio con puerto y la ruta base', () {
    expect(
      AveriaApi.validarServidor('  AVERIA.example:8443/taller/// ').toString(),
      'https://averia.example:8443/taller',
    );
    expect(
      AveriaApi.validarServidor('https://[fd00::10]:8443').toString(),
      'https://[fd00::10]:8443',
    );
  });

  test('Rechaza URLs ambiguas y HTTP fuera del desarrollo local', () {
    for (final entrada in [
      '',
      'https://usuario:clave@averia.example',
      'https://averia.example?clave=x',
      'https://averia.example#seccion',
      'https://averia.example:65536',
      'https://averia.example:0',
      'https://999.1.1.1',
      r'https://averia.example\mal',
      'ftp://averia.example',
      'http://averia.example',
      'http://8.8.8.8:8002',
      'http://172.32.0.1:8002',
    ]) {
      expect(
        () => AveriaApi.validarServidor(entrada),
        throwsA(isA<ErrorApi>()),
        reason: entrada,
      );
    }
    expect(
      AveriaApi.validarServidor('http://10.0.2.2:8002').toString(),
      'http://10.0.2.2:8002',
    );
    expect(
      AveriaApi.validarServidor('http://192.168.1.23:8002').toString(),
      'http://192.168.1.23:8002',
    );
  });

  testWidgets('Guarda el nuevo destino y vuelve a pedir credenciales', (
    tester,
  ) async {
    final original = SharedPreferencesAsyncPlatform.instance;
    SharedPreferencesAsyncPlatform.instance =
        InMemorySharedPreferencesAsync.empty();
    addTearDown(() => SharedPreferencesAsyncPlatform.instance = original);

    final llamadas = <(String, String, String?)>[];
    final api = AveriaApi(
      destino: Uri.parse('https://uno.example:8443'),
      cliente: () => MockClient((peticion) async {
        final url = peticion.url;
        llamadas.add((url.host, url.path, peticion.headers['authorization']));
        final Object? respuesta = switch (url.path) {
          '/api/login' => {
            'token': 'token-${url.host}',
            'user': {
              'id': 1,
              'name': 'Técnico',
              'email': 'taller@example.com',
              'role': 'technician',
            },
          },
          '/api/conversations' => [],
          _ => null,
        };
        return http.Response(jsonEncode(respuesta), 200);
      }),
    );

    Future<void> iniciarSesion() async {
      final campos = find.byType(TextFormField);
      await tester.enterText(campos.at(0), 'taller@example.com');
      await tester.enterText(campos.at(1), 'clave-de-prueba');
      final boton = find.text('Iniciar sesión');
      await tester.ensureVisible(boton);
      await tester.tap(boton);
      await tester.pumpAndSettle();
    }

    Future<void> configurar() async {
      final boton = find.text('URL del servidor');
      await tester.ensureVisible(boton);
      await tester.tap(boton);
      await tester.pumpAndSettle();
    }

    await tester.pumpWidget(AveriaApp(api: api));
    await iniciarSesion();
    expect(
      llamadas,
      contains((
        'uno.example',
        '/api/conversations',
        'Bearer token-uno.example',
      )),
    );
    await tester.tap(find.byTooltip('Perfil y ajustes'));
    await tester.pumpAndSettle();
    await configurar();
    await tester.enterText(
      find.widgetWithText(TextField, 'URL del servidor'),
      'dos.example:9443',
    );
    await tester.tap(find.text('Guardar'));
    await tester.pumpAndSettle();

    expect(find.text('Iniciar sesión'), findsOneWidget);
    expect(
      find.text('Servidor cambiado. Vuelve a iniciar sesión.'),
      findsOneWidget,
    );
    expect(
      llamadas,
      contains(('uno.example', '/api/logout', 'Bearer token-uno.example')),
    );
    expect(llamadas.where((llamada) => llamada.$1 == 'dos.example'), isEmpty);

    await tester.pumpWidget(const SizedBox());
    final restaurada = await leerServidorGuardado();
    expect(restaurada.toString(), 'https://dos.example:9443');
    await tester.pumpWidget(AveriaApp(api: api, servidorGuardado: restaurada));
    await iniciarSesion();
    expect(llamadas, contains(('dos.example', '/api/login', null)));
    expect(
      llamadas,
      contains((
        'dos.example',
        '/api/conversations',
        'Bearer token-dos.example',
      )),
    );

    await tester.pumpWidget(const SizedBox());
    await tester.pumpWidget(AveriaApp(api: api, servidorGuardado: restaurada));
    await configurar();
    await tester.tap(find.text('Usar valor de compilación'));
    await tester.pumpAndSettle();
    expect(await leerServidorGuardado(), isNull);
    await iniciarSesion();
    expect(llamadas.last, (
      'uno.example',
      '/api/conversations',
      'Bearer token-uno.example',
    ));
  });

  testWidgets(
    'Cambiar de servidor no ofrece autocompletar credenciales del anterior',
    (tester) async {
      await tester.pumpWidget(const AveriaApp());
      final campos = tester
          .widgetList<TextField>(find.byType(TextField))
          .toList();
      expect(campos, hasLength(2));
      expect(campos.every((campo) => campo.autofillHints == null), isTrue);
    },
  );

  testWidgets('La caducidad deja terminar la edición de URL', (tester) async {
    final api = AveriaApi(
      destino: Uri.parse('https://uno.example'),
      cliente: () => MockClient((peticion) async {
        final Object datos = peticion.url.path == '/api/login'
            ? {
                'token': 'sesion',
                'user': {
                  'id': 1,
                  'name': 'Técnico',
                  'email': 'taller@example.com',
                  'role': 'technician',
                },
              }
            : [];
        return http.Response(jsonEncode(datos), 200);
      }),
    );
    await tester.pumpWidget(AveriaApp(api: api));
    await tester.enterText(
      find.byType(TextFormField).at(0),
      'taller@example.com',
    );
    await tester.enterText(find.byType(TextFormField).at(1), 'clave-de-prueba');
    await tester.ensureVisible(find.text('Iniciar sesión'));
    await tester.tap(find.text('Iniciar sesión'));
    await tester.pumpAndSettle();
    final caducar = tester.widget<ChatScreen>(find.byType(ChatScreen)).caducar;

    await tester.tap(find.byTooltip('Perfil y ajustes'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('URL del servidor'));
    await tester.tap(find.text('URL del servidor'));
    await tester.pumpAndSettle();

    caducar();
    await tester.pumpAndSettle();
    expect(find.text('Configurar servidor'), findsOneWidget);
    await tester.tap(find.text('Cancelar'));
    await tester.pumpAndSettle();
    expect(find.text('Iniciar sesión'), findsOneWidget);
  });
}
