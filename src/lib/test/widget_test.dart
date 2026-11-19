import 'package:flutter_test/flutter_test.dart';

import 'package:averia_app/main.dart';

void main() {
  testWidgets('La app arranca en la pantalla de login con email', (WidgetTester tester) async {
    await tester.pumpWidget(const AveriaApp());

    expect(find.text('AverIA'), findsOneWidget);
    expect(find.text('Email'), findsOneWidget);
    expect(find.text('Contraseña'), findsOneWidget);
    expect(find.text('Iniciar Sesión'), findsOneWidget);
  });
}
