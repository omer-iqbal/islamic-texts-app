/// The reader's edits to the text that have not reached the app's databases yet,
/// in edits.sqlite (design: code/docs/reviewed-edits.md, "On the phone"). A copy
/// goes to the phone's Downloads; code/pipeline/apply_edits.py reads it and puts
/// the edits into data/text/. When a new build has them, they are cleared here.
///
/// Like study.sqlite, the file is the app's own: a new bundle never replaces it.
library;

import 'dart:convert';
import 'dart:io';

import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import '../study/ids.dart';
import '../words/word_tags.dart';

/// Schema migrations: entry i takes the file from version i to i + 1. Never
/// edit a shipped entry; add a new one. apply_edits.py checks the version
/// (its SCHEMA_VERSION), so a new entry needs a change there too.
const List<List<String>> editMigrations = [
  [
    'CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)',
    '''CREATE TABLE edit (id TEXT PRIMARY KEY,
         kind TEXT NOT NULL,              -- quran_translation | quran_note (later: hadith_translation, hadith_note)
         edition_id TEXT NOT NULL,
         place TEXT NOT NULL,             -- 2:255
         part TEXT NOT NULL DEFAULT '',   -- a note's number; empty for the translation itself
         base_text TEXT,                  -- the text when the edit began; NULL: there was none
         text TEXT,                       -- the new text; NULL: nothing changed (verified only)
         draft TEXT,                      -- unfinished typing; never shown on the reading screens
         verified INTEGER NOT NULL DEFAULT 0,
         status TEXT NOT NULL DEFAULT 'complete', -- own translations: draft | needs_look | complete
         print TEXT NOT NULL DEFAULT '',  -- the printed copy it was checked against
         refs TEXT NOT NULL DEFAULT '[]', -- JSON: other copies looked at
         created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
         device_id TEXT NOT NULL, UNIQUE (kind, edition_id, place, part))''',
  ],
  // 2: who verified, a person id. In meta, person:<id> holds the name and verifier the current one.
  ['ALTER TABLE edit ADD COLUMN verifier TEXT'],
  // 3: the notes read with a verified verse, as JSON (see CoveredNote): its verification covers them.
  ['ALTER TABLE edit ADD COLUMN notes TEXT'],
];

/// A note that a verse was verified with: its edition, the ayah it is stored on, its number, and its
/// text as it was read.
typedef CoveredNote = ({String edition, String at, String note, String text});

String _notesJson(List<CoveredNote> notes) => jsonEncode([
  for (final n in notes) {'edition': n.edition, 'at': n.at, 'note': n.note, 'text': n.text},
]);

List<CoveredNote>? _notesOf(String? json) => json == null
    ? null
    : [
        for (final n in (jsonDecode(json) as List).cast<Map<String, dynamic>>())
          (
            edition: n['edition'] as String,
            at: n['at'] as String,
            note: n['note'] as String,
            text: n['text'] as String,
          ),
      ];

/// The person who verifies on this phone: a short permanent [id] and a [name].
class Verifier {
  const Verifier(this.id, this.name);
  final String id, name;

  /// A person id: a-z first, then a-z, 0-9 or '-', at most 32 (as data/text/people.csv).
  static final idPattern = RegExp(r'^[a-z][a-z0-9-]{0,31}$');
}

/// The file is newer than this app (an older APK was installed over a newer one).
class EditsStoreTooNew implements Exception {
  EditsStoreTooNew(this.fileVersion);
  final int fileVersion;
  @override
  String toString() =>
      'edits.sqlite is version $fileVersion; this app knows up to ${editMigrations.length}. Install the newer app.';
}

/// One passage the reader corrected or verified.
class TextEdit {
  const TextEdit({
    required this.id,
    required this.kind,
    required this.editionId,
    required this.place,
    required this.part,
    required this.baseText,
    required this.text,
    required this.draft,
    required this.verified,
    required this.print,
    required this.updatedAt,
    this.status = 'complete',
    this.verifier = '',
    this.notes,
  });

  final String id, kind, editionId, place, part, print, updatedAt;

  /// The person id of who verified it (empty: not verified, or before version 2).
  final String verifier;

  /// Of a verified translation: the notes read with it (null: not verified, or before version 3).
  final List<CoveredNote>? notes;

  /// Of an own translation: draft, needs_look or complete.
  final String status;
  final String? baseText, text, draft;
  final bool verified;

  /// The text the reading screens show while the edit waits.
  String? get shown => text ?? baseText;

  /// Whether it changes the text (rather than only verifying it).
  bool get changesText => text != null;

  /// Whether it changes only the word-matching tags: no correction, so the verifications stay.
  bool get onlyMatches =>
      text != null && baseText != null && text != baseText && stripWordTags(text!) == stripWordTags(baseText!);

  /// Whether there is anything to send: a change or a verification. A draft alone is not.
  bool get waiting => text != null || verified;

  static TextEdit _of(Map<String, Object?> r) => TextEdit(
    id: r['id'] as String,
    kind: r['kind'] as String,
    editionId: r['edition_id'] as String,
    place: r['place'] as String,
    part: r['part'] as String,
    baseText: r['base_text'] as String?,
    text: r['text'] as String?,
    draft: r['draft'] as String?,
    verified: (r['verified'] as int) == 1,
    print: r['print'] as String,
    updatedAt: r['updated_at'] as String,
    status: r['status'] as String,
    verifier: r['verifier'] as String? ?? '',
    notes: _notesOf(r['notes'] as String?),
  );
}

class EditsStore {
  EditsStore._(this.db, this.deviceId, this.path, this._now);

  final Database db;
  final String deviceId, path;
  final DateTime Function() _now;

  /// Opens (or creates) the store at [path]. [factory] and [now] are for tests.
  static Future<EditsStore> open(String path, {DatabaseFactory? factory, DateTime Function()? now}) async {
    final db = await (factory ?? databaseFactory).openDatabase(
      path,
      options: OpenDatabaseOptions(
        version: editMigrations.length,
        onCreate: (db, _) => _migrate(db, 0, editMigrations.length),
        onUpgrade: (db, from, to) => _migrate(db, from, to),
        onDowngrade: (db, from, _) => throw EditsStoreTooNew(from),
      ),
    );
    final row = await db.rawQuery("SELECT value FROM meta WHERE key = 'device_id'");
    var device = row.isEmpty ? null : row.first['value'] as String;
    if (device == null) {
      device = uuidV7();
      await db.insert('meta', {'key': 'device_id', 'value': device});
    }
    return EditsStore._(db, device, path, now ?? DateTime.now);
  }

  /// The app's own store, beside study.sqlite.
  static Future<EditsStore> openDefault() async => open(p.join(await getDatabasesPath(), 'edits.sqlite'));

  static Future<void> _migrate(Database db, int from, int to) async {
    for (var v = from; v < to; v++) {
      for (final sql in editMigrations[v]) {
        await db.execute(sql);
      }
    }
  }

  Future<void> close() => db.close();

  String _stamp() => _now().toUtc().toIso8601String();

  static const _where = 'kind = ? AND edition_id = ? AND place = ? AND part = ?';

  /// The edit of one passage, if one waits (or a draft is open).
  Future<TextEdit?> find(String kind, String editionId, String place, [String part = '']) async {
    final rows = await db.query('edit', where: '$_where AND deleted = 0', whereArgs: [kind, editionId, place, part]);
    return rows.isEmpty ? null : TextEdit._of(rows.first);
  }

  /// Every edit waiting to be sent, oldest change first. Drafts alone are left out.
  Future<List<TextEdit>> waiting() async => [
    for (final r in await db.query(
      'edit',
      where: 'deleted = 0 AND (text IS NOT NULL OR verified = 1)',
      orderBy: 'updated_at, id',
    ))
      TextEdit._of(r),
  ];

  /// The printed copy last named for [editionId] (empty if none yet).
  Future<String> printFor(String editionId) async {
    final r = await db.query('meta', where: 'key = ?', whereArgs: ['print:$editionId']);
    return r.isEmpty ? '' : r.first['value'] as String;
  }

  Future<void> setPrint(String editionId, String print) =>
      db.insert('meta', {'key': 'print:$editionId', 'value': print}, conflictAlgorithm: ConflictAlgorithm.replace);

  /// Who verifies on this phone (null: not named yet).
  Future<Verifier?> verifier() async {
    final id = await _meta('verifier');
    if (id == null) return null;
    return Verifier(id, await _meta('person:$id') ?? '');
  }

  /// Names who verifies from now on. Earlier verifications keep their own person.
  Future<void> setVerifier(Verifier v) async {
    if (!Verifier.idPattern.hasMatch(v.id) || v.name.trim().isEmpty) {
      throw ArgumentError('a verifier needs an id (a-z, 0-9, -) and a name');
    }
    await db.transaction((t) async {
      for (final kv in {'verifier': v.id, 'person:${v.id}': v.name.trim()}.entries) {
        await t.insert('meta', {'key': kv.key, 'value': kv.value}, conflictAlgorithm: ConflictAlgorithm.replace);
      }
    });
  }

  Future<String?> _meta(String key) async {
    final r = await db.query('meta', where: 'key = ?', whereArgs: [key]);
    return r.isEmpty ? null : r.first['value'] as String;
  }

  /// Saves the reader's text for a passage. [base] is the app's own text of it
  /// (null if it has none); an edit already waiting keeps the base it began
  /// from. A text equal to the base changes nothing; if it is not verified
  /// either, the edit goes (as with [undo]). [print] defaults to the copy last
  /// named for the edition. A verification records the current [verifier] and the
  /// time, and for a translation the [notes] read with it. Returns the edit, or null if none is left.
  Future<TextEdit?> save(
    String kind,
    String editionId,
    String place, {
    String part = '',
    required String? base,
    required String? text,
    bool verified = false,
    String? print,
    List<CoveredNote> notes = const [],
  }) async {
    final old = await _row(kind, editionId, place, part);
    final live = old != null && old['deleted'] == 0;
    final from = live ? old['base_text'] as String? : base;
    final changed = text != null && text != from ? text : null;
    if (changed == null && !verified) {
      if (live) await undo(kind, editionId, place, part: part);
      return null;
    }
    final now = _stamp();
    final printed = print ?? (verified ? await printFor(editionId) : '');
    final who = verified ? (await verifier())?.id : null;
    await _put(old, {
      'kind': kind,
      'edition_id': editionId,
      'place': place,
      'part': part,
      'base_text': from,
      'text': changed,
      'draft': null,
      'verified': verified ? 1 : 0,
      'print': verified ? printed : '',
      'verifier': who,
      'notes': verified ? _notesJson(notes) : null,
      'updated_at': now,
      'deleted': 0,
    });
    return find(kind, editionId, place, part);
  }

  /// Saves the reader's own [text] of a passage of an own translation (data/text/own.csv),
  /// with its [status]. [base] and [baseStatus] are the app's own (null: no text yet); an
  /// empty [text] removes the passage. The same text and state as the app's: the edit goes.
  Future<void> saveOwn(
    String kind,
    String editionId,
    String place, {
    String part = '',
    required String? base,
    required String text,
    String status = 'complete',
    String baseStatus = 'complete',
  }) async {
    final old = await _row(kind, editionId, place, part);
    final live = old != null && old['deleted'] == 0;
    if (text == (base ?? '') && (status == baseStatus || base == null)) {
      if (live) await undo(kind, editionId, place, part: part);
      return;
    }
    await _put(old, {
      'kind': kind,
      'edition_id': editionId,
      'place': place,
      'part': part,
      'base_text': base,
      'text': text,
      'draft': null,
      'verified': 0,
      'status': status,
      'print': '',
      'updated_at': _stamp(),
      'deleted': 0,
    });
  }

  /// Keeps unfinished typing, so that leaving the editor loses nothing. It is
  /// not shown on the reading screens and is not sent.
  Future<void> saveDraft(
    String kind,
    String editionId,
    String place, {
    String part = '',
    required String? base,
    required String draft,
  }) async {
    final old = await _row(kind, editionId, place, part);
    final live = old != null && old['deleted'] == 0;
    await _put(old, {
      'kind': kind,
      'edition_id': editionId,
      'place': place,
      'part': part,
      'base_text': live ? old['base_text'] : base,
      if (!live) 'text': null,
      if (!live) 'verified': 0,
      'draft': draft,
      'updated_at': _stamp(),
      'deleted': 0,
    });
  }

  /// Drops unfinished typing. A draft with nothing waiting under it goes, as with [undo].
  Future<void> clearDraft(String kind, String editionId, String place, {String part = ''}) async {
    final e = await find(kind, editionId, place, part);
    if (e == null) return;
    if (!e.waiting) {
      await undo(kind, editionId, place, part: part);
      return;
    }
    await db.update('edit', {'draft': null, 'updated_at': _stamp()}, where: 'id = ?', whereArgs: [e.id]);
  }

  /// Back to the app's own text. The row stays, marked deleted, so that a
  /// newer pull knows the edit was taken back.
  Future<void> undo(String kind, String editionId, String place, {String part = ''}) => db.update(
    'edit',
    {'deleted': 1, 'draft': null, 'updated_at': _stamp()},
    where: _where,
    whereArgs: [kind, editionId, place, part],
  );

  /// Removes the edits the app's databases now have (asked of [arrived] for
  /// each waiting edit), and the taken-back ones older than [keepTakenBack].
  /// Returns how many went.
  Future<int> clearArrived(
    Future<bool> Function(TextEdit edit) arrived, {
    Duration keepTakenBack = const Duration(days: 90),
  }) async {
    var n = 0;
    for (final e in await waiting()) {
      if (await arrived(e)) n += await db.delete('edit', where: 'id = ?', whereArgs: [e.id]);
    }
    final cut = _now().subtract(keepTakenBack).toUtc().toIso8601String();
    return n + await db.delete('edit', where: 'deleted = 1 AND updated_at < ?', whereArgs: [cut]);
  }

  /// Copies the store to [dir]/edits.sqlite for the computer to pull: VACUUM
  /// INTO a new file, then a rename over the old copy. If the old copy cannot
  /// be replaced (Android may refuse after a reinstall), the next free name
  /// (edits-1.sqlite, ...) is used. Returns the path written.
  Future<String> exportTo(String dir) async {
    await Directory(dir).create(recursive: true);
    final tmp = p.join(dir, 'edits.tmp-${_now().millisecondsSinceEpoch}.sqlite');
    await db.execute('VACUUM INTO ?', [tmp]);
    for (var i = 0; ; i++) {
      final target = p.join(dir, i == 0 ? 'edits.sqlite' : 'edits-$i.sqlite');
      try {
        await File(tmp).rename(target);
        return target;
      } on FileSystemException {
        if (i >= 20) {
          await File(tmp).delete();
          rethrow;
        }
      }
    }
  }

  Future<Map<String, Object?>?> _row(String kind, String editionId, String place, String part) async {
    final r = await db.query('edit', where: _where, whereArgs: [kind, editionId, place, part]);
    return r.isEmpty ? null : r.first;
  }

  Future<void> _put(Map<String, Object?>? old, Map<String, Object?> values) async {
    if (old == null) {
      await db.insert('edit', {
        'id': uuidV7(_now()),
        'created_at': values['updated_at'],
        'device_id': deviceId,
        ...values,
      });
    } else {
      await db.update('edit', values, where: 'id = ?', whereArgs: [old['id']]);
    }
  }
}
