/// The reader's edits over the app's own text (design: code/docs/reviewed-edits.md, "On the
/// phone"). The loaders ask [Edits.current] for each passage's text, so a waiting edit shows
/// at once everywhere; the badge asks it whether a passage is verified. At start, edits that
/// a new build has are cleared from edits.sqlite.
library;

import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'store.dart';

const String translationKind = 'quran_translation', noteKind = 'quran_note';

/// Where the copy for the computer goes on the phone (code/pull_edits.ps1 pulls it).
const String phoneExportDir = '/storage/emulated/0/Download/mushaf-study';

/// One verification: the printed copy and the day.
class Verification {
  const Verification(this.print, this.date, {this.waiting = false});
  final String print, date;

  /// Made on this phone, not yet in the app's databases.
  final bool waiting;
}

/// What the reading screens show about one passage.
class PassageState {
  const PassageState({this.verified, this.edited = false});

  /// The verification of the text shown, if it is verified.
  final Verification? verified;

  /// The text shown is the reader's own correction, waiting to be sent.
  final bool edited;

  static const none = PassageState();
}

String _key(String kind, String editionId, String place, String part) => '$kind|$editionId|$place|$part';

class Edits extends ChangeNotifier {
  Edits._(this._store, this._exportDir);

  /// No store: the app's own text only (tests, and before the store opens).
  static final Edits none = Edits._(null, null);

  /// The app's edits, set at start.
  static Edits current = none;

  final EditsStore? _store;
  final String? _exportDir;
  final Map<String, TextEdit> _waiting = {};
  final Map<String, List<Verification>> _verified = {};

  /// The last export's failure, for the editor to show (null: it worked or none was tried).
  String? exportError;

  bool get canEdit => _store != null;

  /// Opens [store] over the content database [db]: reads the verifications, clears the
  /// edits that [db] now has, and keeps the rest in memory. [exportDir]: where each save
  /// copies the store for the computer (null: no copy).
  static Future<Edits> open(DatabaseExecutor db, EditsStore store, {String? exportDir}) async {
    final e = Edits._(store, exportDir);
    await e._loadVerified(db);
    await store.clearArrived((x) => e._arrived(db, x));
    await e._reload();
    return e;
  }

  Future<void> _loadVerified(DatabaseExecutor db) async {
    final has = await db.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'verification'");
    if (has.isEmpty) return;
    for (final r in await db.rawQuery(
      'SELECT edition_id, surah_no, ayah_no, note_no, print, date FROM verification ORDER BY date',
    )) {
      final kind = (r['note_no'] as String).isEmpty ? translationKind : noteKind;
      (_verified[_key(kind, r['edition_id'] as String, '${r['surah_no']}:${r['ayah_no']}', r['note_no'] as String)] ??=
              [])
          .add(Verification(r['print'] as String, r['date'] as String));
    }
  }

  /// Whether the app's database now has [e]: its text, and its verification if it has one.
  Future<bool> _arrived(DatabaseExecutor db, TextEdit e) async {
    final at = e.place.split(':').map(int.tryParse).toList();
    if (at.length != 2 || at.contains(null)) return false;
    final rows = e.kind == translationKind
        ? await db.rawQuery('SELECT text FROM translation_text WHERE edition_id = ? AND surah_no = ? AND ayah_no = ?', [
            e.editionId,
            at[0],
            at[1],
          ])
        : e.kind == noteKind
        ? await db.rawQuery(
            'SELECT c.text FROM commentary c JOIN word w ON w.word_id = c.first_word_id '
            "WHERE c.edition_id = ? AND c.kind = 'note' AND c.note_no = ? AND w.surah_no = ? AND w.ayah_no = ?",
            [e.editionId, e.part, at[0], at[1]],
          )
        : const <Map<String, Object?>>[];
    if (rows.isEmpty || rows.first['text'] != e.shown) return false;
    if (!e.verified) return true;
    return (_verified[_key(e.kind, e.editionId, e.place, e.part)] ?? const []).any((v) => v.print == e.print);
  }

  Future<void> _reload() async {
    _waiting
      ..clear()
      ..addAll({for (final e in await _store!.waiting()) _key(e.kind, e.editionId, e.place, e.part): e});
  }

  /// The text of a translation to show: the reader's waiting edit, or the app's [text].
  String translation(String editionId, int surah, int ayah, String text) =>
      _waiting[_key(translationKind, editionId, '$surah:$ayah', '')]?.shown ?? text;

  /// The text of note [number] of the notes edition [editionId] on [surah]:[ayah].
  String note(String editionId, int surah, int ayah, String number, String text) =>
      _waiting[_key(noteKind, editionId, '$surah:$ayah', number)]?.shown ?? text;

  /// Whether the passage shown is verified, and whether it is the reader's waiting edit.
  PassageState state(String kind, String editionId, int surah, int ayah, [String part = '']) {
    final k = _key(kind, editionId, '$surah:$ayah', part);
    final e = _waiting[k];
    if (e != null) {
      return PassageState(
        verified: e.verified ? Verification(e.print, e.updatedAt.substring(0, 10), waiting: true) : null,
        edited: e.changesText,
      );
    }
    final v = _verified[k];
    return v == null ? PassageState.none : PassageState(verified: v.last);
  }

  /// The edit waiting for this passage (null: none, or only a draft).
  TextEdit? waiting(String kind, String editionId, int surah, int ayah, [String part = '']) =>
      _waiting[_key(kind, editionId, '$surah:$ayah', part)];

  Future<TextEdit?> draftOf(String kind, String editionId, int surah, int ayah, [String part = '']) async =>
      _store?.find(kind, editionId, '$surah:$ayah', part);

  Future<String> printFor(String editionId) async => await _store?.printFor(editionId) ?? '';

  /// Saves the reader's [text] of a passage whose app text is [base] (the text shown when
  /// the edit began), [verified] or not. Then copies the store for the computer.
  Future<void> save(
    String kind,
    String editionId,
    int surah,
    int ayah, {
    String part = '',
    required String? base,
    required String? text,
    bool verified = false,
    String? print,
  }) async {
    final s = _store;
    if (s == null) return;
    if (print != null && print.isNotEmpty) await s.setPrint(editionId, print);
    await s.save(kind, editionId, '$surah:$ayah', part: part, base: base, text: text, verified: verified, print: print);
    await _changed();
  }

  /// Keeps unfinished typing.
  Future<void> saveDraft(
    String kind,
    String editionId,
    int surah,
    int ayah, {
    String part = '',
    required String? base,
    required String draft,
  }) async => _store?.saveDraft(kind, editionId, '$surah:$ayah', part: part, base: base, draft: draft);

  Future<void> clearDraft(String kind, String editionId, int surah, int ayah, [String part = '']) async =>
      _store?.clearDraft(kind, editionId, '$surah:$ayah', part: part);

  /// Back to the app's own text.
  Future<void> undo(String kind, String editionId, int surah, int ayah, [String part = '']) async {
    final s = _store;
    if (s == null) return;
    await s.undo(kind, editionId, '$surah:$ayah', part: part);
    await _changed();
  }

  Future<void> _changed() async {
    await _reload();
    notifyListeners();
    await export();
  }

  /// Copies the store for the computer; a failure is kept in [exportError], never thrown.
  Future<void> export() async {
    final s = _store, dir = _exportDir;
    if (s == null || dir == null) return;
    try {
      await s.exportTo(dir);
      exportError = null;
    } on Exception catch (e) {
      exportError = e is FileSystemException ? '${e.message} (${e.path})' : '$e';
    }
  }
}
