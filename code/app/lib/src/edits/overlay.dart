/// The reader's edits over the app's own text (design: code/docs/reviewed-edits.md, "On the
/// phone"). The loaders ask [Edits.current] for each passage's text, so a waiting edit shows
/// at once everywhere; the badge asks it whether a passage is verified. At start, edits that
/// a new build has are cleared from edits.sqlite.
library;

import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'store.dart';

const String translationKind = 'quran_translation', noteKind = 'quran_note', quranNoteKind = noteKind;
const String hadithTranslationKind = 'hadith_translation', hadithNoteKind = 'hadith_note';

/// The reader's own translations (data/text/own.csv): named `<language>.own`.
bool isOwn(String editionId) => editionId.endsWith('.own');

/// Where the copy for the computer goes on the phone (code/pull_edits.ps1 pulls it).
const String phoneExportDir = '/storage/emulated/0/Download/mushaf-study';

/// One verification: the printed copy, the day, and who verified it.
class Verification {
  const Verification(this.print, this.date, {this.by = '', this.verifierId = '', this.waiting = false});
  final String print, date;

  /// The verifier's name (their id if the name is not known) and id.
  final String by, verifierId;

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

/// One passage of an own translation to save: see [EditsStore.saveOwn].
class OwnSave {
  const OwnSave(
    this.kind,
    this.editionId,
    this.place, {
    this.part = '',
    required this.base,
    required this.text,
    this.status = 'complete',
    this.baseStatus = 'complete',
  });
  final String kind, editionId, place, part, text, status, baseStatus;
  final String? base;
}

/// The state of an own translation's passage in the database (null: none recorded).
Future<String?> ownStatus(DatabaseExecutor db, String editionId, String at) async {
  final has = await db.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'text_status'");
  if (has.isEmpty) return null;
  final r = await db.rawQuery("SELECT status FROM text_status WHERE edition_id = ? AND at = ? AND note_no = ''", [
    editionId,
    at,
  ]);
  return r.isEmpty ? null : r.first['status'] as String;
}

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
  bool _hadithCleared = false;
  Verifier? _verifier;

  /// Who verifies on this phone (null: not named yet; asked at the first verification).
  Verifier? get verifier => _verifier;

  /// Names who verifies from now on, and copies the store for the computer.
  Future<void> setVerifier(Verifier v) async {
    final s = _store;
    if (s == null) return;
    await s.setVerifier(v);
    _verifier = v;
    await _changed();
  }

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
    e._verifier = await store.verifier();
    return e;
  }

  Future<void> _loadVerified(DatabaseExecutor db) async {
    final has = await db.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'verification'");
    if (has.isEmpty) return;
    final person = (await db.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'person'"))
        .isNotEmpty;
    for (final r in await db.rawQuery(
      'SELECT v.edition_id, v.surah_no, v.ayah_no, v.note_no, v.print, v.verifier, v.verified_at, '
      '${person ? 'p.name' : 'NULL'} AS name FROM verification v '
      '${person ? 'LEFT JOIN person p ON p.person_id = v.verifier ' : ''}ORDER BY v.verified_at',
    )) {
      final kind = (r['note_no'] as String).isEmpty ? translationKind : noteKind;
      final who = r['verifier'] as String;
      (_verified[_key(kind, r['edition_id'] as String, '${r['surah_no']}:${r['ayah_no']}', r['note_no'] as String)] ??=
              [])
          .add(
            Verification(
              r['print'] as String,
              (r['verified_at'] as String).substring(0, 10),
              by: r['name'] as String? ?? who,
              verifierId: who,
            ),
          );
    }
  }

  /// Whether the app's database now has [e]: its text, and its verification if it has one.
  Future<bool> _arrived(DatabaseExecutor db, TextEdit e) async {
    final at = e.place.split(':').map(int.tryParse).toList();
    if (at.length != 2 || at.contains(null)) return false; // hadith: kept until the hadith screen sees it
    if (isOwn(e.editionId)) return _ownArrived(db, e, at[0]!, at[1]!);
    final rows = e.kind == translationKind
        ? await db.rawQuery(
            'SELECT text FROM quran_translation_text WHERE edition_id = ? AND surah_no = ? AND ayah_no = ?',
            [e.editionId, at[0], at[1]],
          )
        : e.kind == noteKind
        ? await db.rawQuery(
            'SELECT c.text FROM quran_commentary c JOIN word w ON w.word_id = c.first_word_id '
            "WHERE c.edition_id = ? AND c.note_no = ? AND w.surah_no = ? AND w.ayah_no = ?",
            [e.editionId, e.part, at[0], at[1]],
          )
        : const <Map<String, Object?>>[];
    if (rows.isEmpty || rows.first['text'] != e.shown) return false;
    if (!e.verified) return true;
    return (_verified[_key(e.kind, e.editionId, e.place, e.part)] ?? const []).any(
      (v) => v.print == e.print && v.verifierId == e.verifier,
    );
  }

  /// An own Quran passage has arrived when the database has its text (none, if removed)
  /// and, for the translation, its state.
  Future<bool> _ownArrived(DatabaseExecutor db, TextEdit e, int surah, int ayah) async {
    final rows = e.kind == translationKind
        ? await db.rawQuery(
            'SELECT text FROM quran_translation_text WHERE edition_id = ? AND surah_no = ? AND ayah_no = ?',
            [e.editionId, surah, ayah],
          )
        : await db.rawQuery(
            'SELECT c.text FROM quran_commentary c JOIN word w ON w.word_id = c.first_word_id '
            "WHERE c.edition_id = ? AND c.note_no = ? AND w.surah_no = ? AND w.ayah_no = ?",
            [e.editionId, e.part, surah, ayah],
          );
    final text = rows.isEmpty ? '' : rows.first['text'] as String;
    if (text != e.text) return false;
    if (e.kind != translationKind || text.isEmpty) return true;
    return await ownStatus(db, e.editionId, e.place) == e.status;
  }

  /// Clears the reader's own hadith edits that the build has, once the hadith database is open
  /// ([hadith]; the states are in [content]). At start only the Quran's are cleared. Once a run.
  Future<void> clearArrivedHadith(DatabaseExecutor hadith, DatabaseExecutor content) async {
    final s = _store;
    if (s == null || _hadithCleared) return;
    _hadithCleared = true;
    final notes = (await hadith.rawQuery(
      "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hadith_translation_note'",
    )).isNotEmpty;
    Future<bool> arrived(TextEdit e) async {
      if (!isOwn(e.editionId) || (e.kind != hadithTranslationKind && e.kind != hadithNoteKind)) return false;
      final id = '${e.editionId}.${e.place.split(':').first}';
      final rows = e.kind == hadithTranslationKind
          ? await hadith.rawQuery(
              'SELECT text FROM hadith_translation_text WHERE translation_id = ? AND hadith_key = ?',
              [id, e.place],
            )
          : notes
          ? await hadith.rawQuery(
              'SELECT text FROM hadith_translation_note WHERE translation_id = ? AND hadith_key = ? AND note_no = ?',
              [id, e.place, e.part],
            )
          : const <Map<String, Object?>>[];
      final text = rows.isEmpty ? '' : rows.first['text'] as String;
      if (text != e.text) return false;
      if (e.kind != hadithTranslationKind || text.isEmpty) return true;
      return await ownStatus(content, e.editionId, e.place) == e.status;
    }

    if (await s.clearArrived(arrived) > 0) {
      await _reload();
      notifyListeners();
    }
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
    if (e != null && e.onlyMatches && !e.verified) {
      // Matching changes no word: the passage stays as verified as it was.
      final v = _verified[k];
      return v == null ? PassageState.none : PassageState(verified: v.last);
    }
    if (e != null) {
      return PassageState(
        verified: e.verified
            ? Verification(
                e.print,
                e.updatedAt.substring(0, 10),
                by: e.verifier == _verifier?.id ? _verifier!.name : e.verifier,
                verifierId: e.verifier,
                waiting: true,
              )
            : null,
        edited: e.changesText,
      );
    }
    final v = _verified[k];
    return v == null ? PassageState.none : PassageState(verified: v.last);
  }

  /// Every edit waiting to be sent (drafts alone are not), for the Progress screen.
  Iterable<TextEdit> get waitingEdits => _waiting.values;

  /// Every passage the app's own text has a verification of: (kind, edition, place, part).
  Iterable<(String, String, String, String)> get verifiedPassages => _verified.keys.map((k) {
    final p = k.split('|');
    return (p[0], p[1], p[2], p[3]);
  });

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

  /// The reader's waiting edits of one place of an own translation (its text and its notes).
  Iterable<TextEdit> ownWaiting(String textKind, String noteKind, String editionId, String place) => _waiting.values
      .where((e) => e.editionId == editionId && e.place == place && (e.kind == textKind || e.kind == noteKind));

  /// Saves the reader's own passages of one place in one go, then copies the store for the computer.
  Future<void> saveOwn(List<OwnSave> saves) async {
    final s = _store;
    if (s == null) return;
    for (final x in saves) {
      await s.saveOwn(
        x.kind,
        x.editionId,
        x.place,
        part: x.part,
        base: x.base,
        text: x.text,
        status: x.status,
        baseStatus: x.baseStatus,
      );
    }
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
