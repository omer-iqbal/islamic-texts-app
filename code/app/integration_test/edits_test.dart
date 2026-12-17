// The edits store and the editor's markers on the phone, with the phone's own sqlite and fonts.
// It uses a test file in the app's database folder, never the reader's edits.sqlite, and copies
// it to a test folder there, never to Downloads. Run by check.ps1 -Phone.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/edits/markers.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:mushaf_study/src/urdu.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('the store saves and copies itself with the phone\'s sqlite', (tester) async {
    await tester.runAsync(() async {
      final dir = p.join(await getDatabasesPath(), 'edits_test');
      if (Directory(dir).existsSync()) Directory(dir).deleteSync(recursive: true);
      Directory(dir).createSync(recursive: true);
      final store = await EditsStore.open(p.join(dir, 'edits.sqlite'));
      try {
        await store.save('quran_translation', 'en.test', '1:1', base: 'One.', text: 'One!');
        final out = p.join(dir, 'copy');
        final first = await store.exportTo(out);
        await store.save('quran_note', 'en.test', '1:1', part: '1', base: 'N.', text: null, verified: true, print: 'P');
        expect(await store.exportTo(out), first, reason: 'the copy is replaced in place');
        final copy = await openDatabase(first, readOnly: true, singleInstance: false);
        expect(await copy.getVersion(), editMigrations.length);
        expect((await copy.query('edit')).length, 2);
        await copy.close();
      } finally {
        await store.close();
        Directory(dir).deleteSync(recursive: true);
      }
    });
  });

  testWidgets('markers are raised labels in an English and an Urdu field', (tester) async {
    final en = MarkerController.of('Praise[^1] be to God,[^25a] Lord of the worlds.');
    final ur = MarkerController.of('سب تعریف[^1] اللہ کے لیے');
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Column(
            children: [
              TextField(key: const ValueKey('en'), controller: en, maxLines: null),
              TextField(
                key: const ValueKey('ur'),
                controller: ur,
                maxLines: null,
                textDirection: TextDirection.rtl,
                style: urduStyle(),
              ),
            ],
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('25a'), findsOneWidget);
    expect(find.text('1'), findsNWidgets(2));
    // Typing after the Urdu marker keeps it, and it is written back as [^1].
    ur.value = ur.value.copyWith(text: '${ur.text}۔');
    await tester.pump();
    expect(ur.markedText.endsWith('ے۔'), isTrue);
    expect(ur.labels, ['1']);
    expect(en.markedText, 'Praise[^1] be to God,[^25a] Lord of the worlds.');
  });
}
