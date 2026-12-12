import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:zari3atna/main.dart';

void main() {
  test('debug can connect to loopback and release requires HTTPS', () {
    expect(resolveSite('', debug: true)?.host, 'localhost');
    expect(resolveSite('', debug: false), isNull);
    expect(resolveSite('http://example.com', debug: true), isNull);
    expect(resolveSite('https://example.com', debug: false)?.scheme, 'https');
  });

  testWidgets('desktop shows the mobile setup message', (tester) async {
    await tester.pumpWidget(const Zari3atnaApp());
    expect(find.byType(MaterialApp), findsOneWidget);
    expect(find.textContaining('Open ZARI3ATNA on Android or iOS'), findsOneWidget);
  });
}
