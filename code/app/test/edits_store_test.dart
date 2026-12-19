import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

const tr = 'quran_translation', note = 'quran_note';

void main() {
  sqfliteFfiInit();
  late Directory dir;
  late EditsStore store;
  var now = DateTime.utc(2026, 12, 17, 10);

  Future<EditsStore> openStore() =>
      EditsStore.open(p.join(dir.path, 'edits.sqlite'), factory: databaseFactoryFfi, now: () => now);

  setUp(() async {
    dir = await Directory.systemTemp.createTemp('edits_store_test');
    now = DateTime.utc(2026, 12, 17, 10);
    store = await openStore();
  });
  tearDown(() async {
    await store.close();
    await dir.delete(recursive: true);
  });

  test('a new file has the tables and the version apply_edits.py reads', () async {
    expect(await store.db.getVersion(), editMigrations.length);
    final cols = {for (final r in await store.db.rawQuery('PRAGMA table_info(edit)')) r['name'] as String};
    expect(cols, containsAll(['kind', 'edition_id', 'place', 'part', 'base_text', 'text', 'verified', 'print']));
    expect(store.deviceId, isNotEmpty);
  });

  test('a file of version 1 is upgraded: its edits stay, verifier is added', () async {
    await store.close();
    final path = p.join(dir.path, 'edits.sqlite');
    await File(path).delete();
    final old = await databaseFactoryFfi.openDatabase(path);
    for (final sql in editMigrations.first) {
      await old.execute(sql);
    }
    await old.insert('edit', {
      'id': 'x1', 'kind': tr, 'edition_id': 'en.a', 'place': '1:2', 'text': 'Two!', 'created_at': 't',
      'updated_at': 't', 'device_id': 'd', //
    });
    await old.setVersion(1);
    await old.close();
    store = await openStore();
    expect(await store.db.getVersion(), editMigrations.length);
    final e = (await store.waiting()).single;
    expect((e.text, e.verifier), ('Two!', ''));
  });

  test('a verification records who verifies; earlier ones keep their person', () async {
    expect(await store.verifier(), isNull);
    final before = await store.save(tr, 'en.a', '2:1', base: 'Three.', text: null, verified: true, print: 'P');
    expect(before!.verifier, '', reason: 'nobody named yet');
    await store.setVerifier(const Verifier('tester', 'A Tester'));
    expect(((await store.verifier())!.id, (await store.verifier())!.name), ('tester', 'A Tester'));
    final v = await store.save(tr, 'en.a', '1:2', base: 'Two.', text: null, verified: true, print: 'P');
    expect(v!.verifier, 'tester');
    await store.setVerifier(const Verifier('other', 'Another'));
    expect((await store.find(tr, 'en.a', '1:2'))!.verifier, 'tester');
    final c = await store.save(tr, 'en.a', '1:1', base: 'One.', text: 'One!');
    expect(c!.verifier, '', reason: 'a correction alone is not a verification');
    expect(() => store.setVerifier(const Verifier('Bad Id', 'X')), throwsArgumentError);
  });

  test('a newer file is refused', () async {
    await store.db.setVersion(editMigrations.length + 1);
    await store.close();
    await expectLater(openStore(), throwsA(isA<EditsStoreTooNew>()));
    store = await openStore().catchError((_) async {
      await File(p.join(dir.path, 'edits.sqlite')).delete();
      return openStore();
    });
  });

  test('a correction waits, keeps the base it began from, and is shown', () async {
    final e = await store.save(tr, 'en.a', '1:2', base: 'Two.', text: 'Two!');
    expect((e!.baseText, e.text, e.shown, e.verified, e.changesText), ('Two.', 'Two!', 'Two!', false, true));
    now = now.add(const Duration(minutes: 1));
    // The screen now shows the edit, so it passes that as the base; the edit keeps the first one.
    final e2 = await store.save(tr, 'en.a', '1:2', base: 'Two!', text: 'Two!!');
    expect((e2!.id, e2.baseText, e2.text), (e.id, 'Two.', 'Two!!'));
    expect((await store.waiting()).map((x) => x.place), ['1:2']);
  });

  test('back to the base is an undo; verifying it keeps a verification only', () async {
    await store.save(tr, 'en.a', '1:2', base: 'Two.', text: 'Two!');
    expect(await store.save(tr, 'en.a', '1:2', base: 'Two!', text: 'Two.'), isNull);
    expect(await store.find(tr, 'en.a', '1:2'), isNull);
    await store.setPrint('en.a', 'A publisher, 1990');
    final v = await store.save(tr, 'en.a', '1:2', base: 'Two.', text: 'Two.', verified: true);
    expect((v!.text, v.shown, v.verified, v.print, v.changesText), (null, 'Two.', true, 'A publisher, 1990', false));
    final n = await store.save(note, 'en.a', '1:1', part: '5', base: 'N.', text: null, verified: true, print: 'P2');
    expect((n!.part, n.print), ('5', 'P2'));
    expect(await store.waiting(), hasLength(2));
  });

  test('a draft is kept but not sent, and does not touch a waiting edit', () async {
    await store.saveDraft(tr, 'en.a', '2:1', base: 'Three.', draft: 'Thr');
    expect((await store.find(tr, 'en.a', '2:1'))!.draft, 'Thr');
    expect(await store.waiting(), isEmpty);
    await store.save(tr, 'en.a', '1:2', base: 'Two.', text: 'Two!');
    await store.saveDraft(tr, 'en.a', '1:2', base: 'Two!', draft: 'Two!?');
    final e = (await store.find(tr, 'en.a', '1:2'))!;
    expect((e.baseText, e.text, e.draft, e.shown), ('Two.', 'Two!', 'Two!?', 'Two!'));
    await store.save(tr, 'en.a', '1:2', base: 'Two!', text: 'Two?');
    expect((await store.find(tr, 'en.a', '1:2'))!.draft, isNull);
  });

  test('undo keeps a deleted row; a new edit after it starts from the base given', () async {
    await store.save(tr, 'en.a', '1:2', base: 'Two.', text: 'Two!');
    await store.undo(tr, 'en.a', '1:2');
    expect(await store.find(tr, 'en.a', '1:2'), isNull);
    expect((await store.db.query('edit')).single['deleted'], 1);
    final e = await store.save(tr, 'en.a', '1:2', base: 'Two (new build).', text: 'Two!');
    expect(e!.baseText, 'Two (new build).');
  });

  test('arrived edits are cleared, others stay; old undone rows go', () async {
    await store.save(tr, 'en.a', '1:2', base: 'Two.', text: 'Two!');
    await store.save(tr, 'en.a', '2:1', base: 'Three.', text: 'Three!');
    await store.save(tr, 'en.b', '1:1', base: 'Uno.', text: 'Uno!');
    await store.undo(tr, 'en.b', '1:1');
    now = now.add(const Duration(days: 100));
    final gone = await store.clearArrived((e) async => e.place == '1:2');
    expect(gone, 2);
    expect((await store.db.query('edit')).map((r) => r['place']), ['2:1']);
  });

  test('the copy for the computer is a whole store, replaced on each export', () async {
    await store.save(tr, 'en.a', '1:2', base: 'Two.', text: 'Two!');
    final out = p.join(dir.path, 'Download', 'mushaf-study');
    final first = await store.exportTo(out);
    expect(p.basename(first), 'edits.sqlite');
    await store.save(tr, 'en.a', '2:1', base: 'Three.', text: 'Three!');
    expect(await store.exportTo(out), first);
    expect(Directory(out).listSync().map((f) => p.basename(f.path)), ['edits.sqlite']);
    final copy = await databaseFactoryFfi.openDatabase(first, options: OpenDatabaseOptions(readOnly: true));
    expect(await copy.getVersion(), editMigrations.length);
    expect(await copy.query('edit'), hasLength(2));
    await copy.close();
  });
}
