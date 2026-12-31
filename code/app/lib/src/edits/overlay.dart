/// The reader's edits over the app's own text (design: code/docs/reviewed-edits.md, "On the
/// phone"). The loaders ask [Edits.current] for each passage's text, so a waiting edit shows
/// at once everywhere; the badge asks it whether a passage is verified. At start, edits that
/// a new build has are cleared from edits.sqlite.
library;

import 'dart:io';

import 'package:flutter/foundation.dart' show listEquals;
import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../notes/editions.dart';
import '../notes/page_span.dart';
import '../notes/print_pages.dart';
import '../notes/verse_groups.dart';
import 'hadith_text.dart';
import 'store.dart';

const String translationKind = 'quran_translation', noteKind = 'quran_note', quranNoteKind = noteKind;

/// A tafsir's passage; its place is the passage's key ('2:1-5', '2:intro').
const String tafsirKind = 'tafsir';

/// The page of the print on which a verse's translation or a commentary's passage starts, corrected: its text is
/// the page ('305', or '3:5' with a volume). No part of the text, so a verification stays.
const String pageKind = 'page';

/// Whether a verse starts a group of verses that the translation's print sets as one text, or goes on with the verse
/// before it: corrected, its text is one of these two. No part of the text either.
const String groupKind = 'group', groupFirst = 'first', groupJoined = 'joined';

/// A hadith's Arabic; the edition is its print's name, the place its key ('bukhari:12').
const String hadithTextKind = 'hadith_text';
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

/// The verse of a translation that a note was opened from.
typedef VerseOfNote = ({String editionId, int surah, int ayah});

/// A passage checked against its printed copy: [text] is the text shown.
typedef VerifiedPassage = ({String kind, String editionId, String place, String text, String print});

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
  Edits._(this._store, this._exportDir, [this._db]);

  /// No store: the app's own text only (tests, and before the store opens).
  static final Edits none = Edits._(null, null);

  /// The app's edits, set at start.
  static Edits current = none;

  final EditsStore? _store;
  final String? _exportDir;

  /// The content database: the translations and their notes.
  final DatabaseExecutor? _db;
  final Map<String, String> _people = {};
  final Map<String, TextEdit> _waiting = {};
  final Map<String, List<Verification>> _verified = {};

  /// The verses ('edition|2:255') with a note whose correction waits: the app's own verification of them
  /// was of the note as it was.
  final Set<String> _notesCorrected = {};

  /// The verses that open a corrected note, looked up once.
  final Map<String, List<String>> _versesOf = {};
  bool _hadithCleared = false;
  Future<void>? _tafsirOpened, _hadithOpened;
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
    final e = Edits._(store, exportDir, db);
    await e._loadVerified(db);
    await store.clearArrived((x) => e._arrived(db, x));
    await e._reload();
    e._verifier = await store.verifier();
    return e;
  }

  Future<void> _loadVerified(DatabaseExecutor db) async {
    final has = await db.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'verification'");
    if (has.isEmpty) return;
    if ((await db.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'person'")).isNotEmpty) {
      for (final r in await db.rawQuery('SELECT person_id, name FROM person')) {
        _people[r['person_id'] as String] = r['name'] as String;
      }
    }
    // A verse is verified with its notes (the user, 2026-12-25): no row is of a note alone.
    for (final r in await db.rawQuery(
      'SELECT edition_id, surah_no, ayah_no, print, verifier, verified_at FROM verification '
      "WHERE note_no = '' ORDER BY verified_at",
    )) {
      _addVerified(translationKind, '${r['surah_no']}:${r['ayah_no']}', r);
    }
  }

  void _addVerified(String kind, String place, Map<String, Object?> r) {
    final who = r['verifier'] as String;
    (_verified[_key(kind, r['edition_id'] as String, place, '')] ??= []).add(
      Verification(
        r['print'] as String,
        (r['verified_at'] as String).substring(0, 10),
        by: _people[who] ?? who,
        verifierId: who,
      ),
    );
  }

  /// Reads the commentaries' verifications (tafsir_verification, t02_tafsir_db.py) and clears the
  /// reader's own that the build has. Called whenever the tafsir database is asked for; done once.
  Future<void> openTafsir(DatabaseExecutor tafsir) =>
      _store == null ? Future.value() : _tafsirOpened ??= _openTafsir(tafsir);

  Future<void> _openTafsir(DatabaseExecutor tafsir) async {
    final has = await tafsir.rawQuery(
      "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'tafsir_verification'",
    );
    if (has.isEmpty) return;
    final rows = await tafsir.rawQuery(
      'SELECT edition_id, place, print, verifier, verified_at FROM tafsir_verification ORDER BY verified_at',
    );
    for (final r in rows) {
      _addVerified(tafsirKind, r['place'] as String, r);
    }
    // A passage whose text is another one in this build is not the one that was verified.
    final s = _store!;
    var changed = false;
    for (final e in _waiting.values.where((e) => e.kind == tafsirKind).toList()) {
      final text = await tafsir.rawQuery('SELECT text FROM tafsir_passage WHERE edition_id = ? AND place = ?', [
        e.editionId,
        e.place,
      ]);
      if (text.isEmpty || text.first['text'] == e.shown) continue;
      await s.undo(e.kind, e.editionId, e.place);
      changed = true;
    }
    Future<bool> arrived(TextEdit e) async {
      if (e.kind == tafsirKind) return _hasVerification(e);
      if (e.kind != pageKind) return false;
      final has = await tafsir.rawQuery(
        'SELECT first_page, last_page FROM tafsir_passage WHERE edition_id = ? AND place = ?',
        [e.editionId, e.place],
      );
      if (has.isEmpty) return false;
      final now = PageSpan.between(has.first['first_page'] as String?, has.first['last_page'] as String?);
      return PageSpan.arrived(now, e.baseText ?? '', e.text!);
    }

    if (await s.clearArrived(arrived) > 0) changed = true;
    if (changed) await _reload();
    if (rows.isNotEmpty || changed) notifyListeners();
  }

  /// [openTafsir] for the hadith's Arabic (hadith_text_verification, hadith_db.py) and its pages.
  Future<void> openHadith(DatabaseExecutor hadith) =>
      _store == null ? Future.value() : _hadithOpened ??= _openHadith(hadith);

  Future<void> _openHadith(DatabaseExecutor hadith) async {
    final has = await hadith.rawQuery(
      "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hadith_text_verification'",
    );
    if (has.isEmpty) return;
    final rows = await hadith.rawQuery(
      'SELECT edition_id, hadith_key, print, verifier, verified_at FROM hadith_text_verification ORDER BY verified_at',
    );
    for (final r in rows) {
      _addVerified(hadithTextKind, r['hadith_key'] as String, r);
    }
    final s = _store!;
    var changed = false;
    // Verified as it was: another text in this build is not the one that was verified.
    for (final e in _waiting.values.where((e) => e.kind == hadithTextKind && !e.changesText).toList()) {
      if ((await loadHadithArabic(hadith, e.place))?.text == e.shown) continue;
      await s.undo(e.kind, e.editionId, e.place);
      changed = true;
    }
    Future<bool> arrived(TextEdit e) async {
      if (e.kind != hadithTextKind && (e.kind != pageKind || int.tryParse(e.place.split(':').first) != null)) {
        return false;
      }
      final now = await loadHadithArabic(hadith, e.place);
      if (now == null || now.editionId != e.editionId) return false; // a commentary's introduction, 'intro:1'
      if (e.kind == pageKind) return now.page == e.text;
      return now.text == e.shown && (!e.verified || _hasVerification(e));
    }

    if (await s.clearArrived(arrived) > 0) changed = true;
    if (changed) await _reload();
    if (rows.isNotEmpty || changed) notifyListeners();
  }

  /// Whether the app has this verification: the same passage, printed copy and person.
  bool _hasVerification(TextEdit e) => (_verified[_key(e.kind, e.editionId, e.place, e.part)] ?? const []).any(
    (v) => v.print == e.print && v.verifierId == e.verifier,
  );

  /// Whether the app's database now has [e]: its text, and its verification if it has one.
  Future<bool> _arrived(DatabaseExecutor db, TextEdit e) async {
    final at = e.place.split(':').map(int.tryParse).toList();
    if (at.length != 2 || at.contains(null)) return false; // hadith: kept until the hadith screen sees it
    if (isOwn(e.editionId)) return _ownArrived(db, e, at[0]!, at[1]!);
    if (e.kind == pageKind && e.part.isNotEmpty) {
      return PageSpan.arrived(await notePage(db, e.editionId, at[0]!, at[1]!, e.part), e.baseText ?? '', e.text!);
    }
    if (e.kind == pageKind) {
      final has = await printPages(db, 'edition_id = ? AND surah_no = ? AND ayah_no = ?', [e.editionId, at[0], at[1]]);
      return PageSpan.arrived(has[(e.editionId, at[0]!, at[1]!)], e.baseText ?? '', e.text!);
    }
    if (e.kind == groupKind) {
      final has = (await verseGroups(db, at[0]!))[e.editionId];
      return has != null && has.starts.contains(at[1]) == (e.text == groupFirst);
    }
    if (e.verified && !_hasVerification(e)) return false; // first: it needs no look at the texts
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
    if (rows.isEmpty) return false;
    final now = rows.first['text'] as String;
    final shown = e.shown;
    if (now != shown) {
      if (shown == null || now == e.baseText) return false;
      if (now != romanAsIn(now, shown) && !sameButForQuoteMarks(now, shown)) return false;
    }
    final notes = e.verified ? e.notes : null;
    if (notes != null && !listEquals(notes, await _notesOf(db, e.editionId, at[0]!, at[1]!, e.shown!))) return false;
    return true;
  }

  /// Whether [app] is [text] with curly quote marks where it has straight ones. An edit begun before the verses of
  /// Yusuf Ali got the print's marks comes back with them (print_quotes.py): it has arrived all the same.
  static bool sameButForQuoteMarks(String app, String text) {
    if (app.length != text.length) return false;
    const straight = {0x201C: 0x22, 0x201D: 0x22, 0x2018: 0x27, 0x2019: 0x27};
    for (var i = 0; i < app.length; i++) {
      final a = app.codeUnitAt(i), b = text.codeUnitAt(i);
      if (a != b && straight[a] != b) return false;
    }
    return true;
  }

  /// [text] with the references that [app] has as the print writes them ("ii. 255" for 2:255, "[v. 85](quran:5:82)"
  /// for 5:82) written so. An edit begun before the notes got them comes back with them (roman_refs.py): it has
  /// arrived all the same.
  static String romanAsIn(String app, String text) =>
      text.replaceAllMapped(RegExp(r'(?<![\d:])(\d{1,3}):(\d{1,3})(?![\d:])(-\d{1,3}(?![\d:]))?'), (m) {
        final start = '${m[1]}:${m[2]}', end = m[3] ?? '';
        for (final (address, rest) in [('$start$end', ''), (start, end)]) {
          final other = RegExp('\\[[ivxlc]+\\. [\\d-]+\\]\\(quran:${RegExp.escape(address)}\\)').firstMatch(app);
          if (other != null) return '${other[0]}$rest';
        }
        final printed = '${roman(int.parse(m[1]!))}. ${m[2]}';
        return RegExp('\\b${RegExp.escape(printed)}(?!\\d)').hasMatch(app) ? '$printed$end' : m[0]!;
      });

  /// [n] in small Roman numerals.
  static String roman(int n) {
    const signs = {100: 'c', 90: 'xc', 50: 'l', 40: 'xl', 10: 'x', 9: 'ix', 5: 'v', 4: 'iv', 1: 'i'};
    final out = StringBuffer();
    for (final MapEntry(key: value, value: sign) in signs.entries) {
      for (; n >= value; n -= value) {
        out.write(sign);
      }
    }
    return out.toString();
  }

  /// The notes that the markers of a translation's [text] open, as [db] has them.
  static Future<List<CoveredNote>> _notesOf(
    DatabaseExecutor db,
    String edition,
    int surah,
    int ayah,
    String text,
  ) async => [
    for (final n in await verseNotes(db, edition, surah, ayah, text))
      (edition: n.editionId, at: '${n.surah}:${n.ayah}', note: n.number, text: n.text),
  ];

  /// The notes read with a translation, as shown: the reader's waiting corrections over the app's.
  Future<List<CoveredNote>> _shownNotes(String edition, String place, String text) async {
    final db = _db;
    final at = place.split(':').map(int.tryParse).toList();
    if (db == null || at.length != 2 || at.contains(null)) return const [];
    final out = <CoveredNote>[];
    for (final number in {for (final m in noteMarker.allMatches(text)) m[1]!}) {
      final n = await openedNote(db, edition, at[0]!, at[1]!, number);
      if (n == null) continue;
      final shown = note(n.editionId, n.surah, n.ayah, n.number, n.text);
      if (shown.isEmpty) continue; // not written yet
      out.add((edition: n.editionId, at: '${n.surah}:${n.ayah}', note: n.number, text: shown));
    }
    return out;
  }

  /// The note that marker [number] opens in translation [edition] of [surah]:[ayah]: the app's; or one the reader
  /// wrote that is waiting, on this ayah or else the first of the surah; or an empty one of this ayah, to be
  /// written. [note] gives its text as shown.
  Future<Note?> openedNote(DatabaseExecutor db, String edition, int surah, int ayah, String number) async {
    final has = await loadNote(db, edition, surah, ayah, number);
    if (has != null) return has;
    final empty = await emptyNote(db, edition, surah, ayah, number);
    if (empty == null || _waiting.containsKey(_key(noteKind, empty.editionId, '$surah:$ayah', number))) return empty;
    final others = [
      for (final e in _waiting.values)
        if (e.kind == noteKind && e.editionId == empty.editionId && e.part == number && e.place.startsWith('$surah:'))
          int.parse(e.place.split(':').last),
    ]..sort();
    return others.isEmpty ? empty : emptyNote(db, edition, surah, others.first, number);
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
    final corrected = <String>{};
    for (final e in _waiting.values) {
      final at = e.place.split(':').map(int.tryParse).toList();
      if (e.kind != noteKind || !e.changesText || isOwn(e.editionId) || at.length != 2 || at.contains(null)) continue;
      corrected.addAll(
        _versesOf[_key(e.kind, e.editionId, e.place, e.part)] ??= [
          for (final (edition, ayah) in await versesOfNote(_db!, e.editionId, at[0]!, at[1]!, e.part))
            '$edition|${at[0]}:$ayah',
        ],
      );
    }
    _notesCorrected
      ..clear()
      ..addAll(corrected);
  }

  /// The text of a translation to show: the reader's waiting edit, or the app's [text].
  String translation(String editionId, int surah, int ayah, String text) =>
      _waiting[_key(translationKind, editionId, '$surah:$ayah', '')]?.shown ?? text;

  /// The pages of the print on which the passage at [place], or its note [part], stands: the app's [page], with the
  /// reader's correction.
  String? pageAt(String editionId, String place, String? page, [String part = '']) {
    final e = _waiting[_key(pageKind, editionId, place, part)], text = e?.shown;
    return e == null || text == null ? page : PageSpan.corrected(page ?? '', e.baseText ?? '', text) ?? text;
  }

  /// Corrects those pages; the app's own [base] again takes the correction back.
  Future<void> savePage(
    String editionId,
    String place, {
    String part = '',
    required String base,
    required String page,
  }) async {
    final s = _store;
    if (s == null) return;
    await s.save(pageKind, editionId, place, part: part, base: base, text: page);
    await _changed();
  }

  /// The groups of verses to show: the app's [app], with the reader's corrections.
  SurahGroups groupsOf(String editionId, SurahGroups app) {
    final starts = {...app.starts};
    for (final e in _waiting.values) {
      final [s, a, ...] = [...e.place.split(':').map(int.tryParse), null, null];
      if (e.kind != groupKind || e.editionId != editionId || s != app.surah || a == null) continue;
      e.text == groupFirst ? starts.add(a) : starts.remove(a);
    }
    return SurahGroups(app.surah, app.ayahs, starts);
  }

  /// Makes [first]..[last] one group: each verse whose place in the groups changes is a correction. [app]: the app's own
  /// groups; a verse that is again as it is there takes its correction back.
  Future<void> saveGroup(String editionId, SurahGroups app, int first, int last) async {
    final s = _store;
    if (s == null) return;
    String at(SurahGroups g, int ayah) => g.starts.contains(ayah) ? groupFirst : groupJoined;
    final now = groupsOf(editionId, app), next = now.withGroup(first, last);
    for (var a = 2; a <= app.ayahs; a++) {
      if (at(now, a) == at(next, a)) continue;
      await s.save(groupKind, editionId, '${app.surah}:$a', base: at(app, a), text: at(next, a));
    }
    await _changed();
  }

  /// The text of note [number] of the notes edition [editionId] on [surah]:[ayah].
  String note(String editionId, int surah, int ayah, String number, String text) =>
      _waiting[_key(noteKind, editionId, '$surah:$ayah', number)]?.shown ?? text;

  /// Whether the passage shown is verified, and whether it is the reader's waiting edit.
  /// A translation is verified with its notes, so a corrected note takes the mark away too.
  PassageState state(String kind, String editionId, int surah, int ayah, [String part = '']) =>
      stateAt(kind, editionId, '$surah:$ayah', part);

  /// [state] of the passage at [place] ('2:255', or a tafsir's '2:1-5').
  PassageState stateAt(String kind, String editionId, String place, [String part = '']) {
    final k = _key(kind, editionId, place, part);
    final e = _waiting[k];
    PassageState built() {
      final v = kind == translationKind && _notesCorrected.contains('$editionId|$place') ? null : _verified[k];
      return v == null ? PassageState.none : PassageState(verified: v.last);
    }

    // Matching changes no word: the passage stays as verified as it was.
    if (e != null && e.onlyMatches && !e.verified) return built();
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
    return built();
  }

  /// The state of a note opened from [verse]: verified when that verse is, with its notes.
  PassageState noteState(String editionId, String place, String number, VerseOfNote verse) => PassageState(
    verified: state(translationKind, verse.editionId, verse.surah, verse.ayah).verified,
    edited: _waiting[_key(noteKind, editionId, place, number)]?.changesText ?? false,
  );

  /// Every edit waiting to be sent (drafts alone are not), for the Progress screen.
  Iterable<TextEdit> get waitingEdits => _waiting.values;

  /// Every passage the app's own text has a verification of: (kind, edition, place, part).
  Iterable<(String, String, String, String)> get verifiedPassages => _verified.keys.map((k) {
    final p = k.split('|');
    return (p[0], p[1], p[2], p[3]);
  });

  /// The edit waiting for this passage (null: none, or only a draft).
  TextEdit? waiting(String kind, String editionId, int surah, int ayah, [String part = '']) =>
      waitingAt(kind, editionId, '$surah:$ayah', part);

  TextEdit? waitingAt(String kind, String editionId, String place, [String part = '']) =>
      _waiting[_key(kind, editionId, place, part)];

  Future<TextEdit?> draftOf(String kind, String editionId, String place, [String part = '']) async =>
      _store?.find(kind, editionId, place, part);

  Future<String> printFor(String editionId) async => await _store?.printFor(editionId) ?? '';

  /// Names the printed copy that [editionId] is checked against from now on.
  Future<void> setPrint(String editionId, String print) async {
    final s = _store;
    if (s == null) return;
    await s.setPrint(editionId, print);
    await export();
  }

  /// Records that each of [passages], as shown, matches its printed copy; a translation with the notes
  /// its markers open. Then copies the store for the computer, once.
  Future<void> verify(List<VerifiedPassage> passages) async {
    final s = _store;
    if (s == null) return;
    for (final p in passages) {
      await s.setPrint(p.editionId, p.print);
      await s.save(
        p.kind,
        p.editionId,
        p.place,
        base: p.text,
        text: p.text,
        verified: true,
        print: p.print,
        notes: p.kind == translationKind ? await _shownNotes(p.editionId, p.place, p.text) : const [],
      );
    }
    await _changed();
  }

  /// Takes the reader's waiting verification back; a correction they made stays.
  Future<void> unverify(String kind, String editionId, String place) async {
    if (!await _unverify(kind, editionId, place)) return;
    await _changed();
  }

  /// [unverify] for each of [passages], just verified together.
  Future<void> unverifyAll(List<VerifiedPassage> passages) async {
    for (final p in passages) {
      await _unverify(p.kind, p.editionId, p.place);
    }
    await _changed();
  }

  Future<bool> _unverify(String kind, String editionId, String place) async {
    final s = _store, e = waitingAt(kind, editionId, place);
    if (s == null || e == null) return false;
    await s.save(kind, editionId, place, base: e.baseText, text: e.text);
    return true;
  }

  /// A note's text is now [text] (corrected, or a correction taken back; null: it is gone): the waiting
  /// verifications that covered it with another text end, in every translation that uses the note. So do those
  /// made before the note was written, of a verse with its marker.
  Future<void> _noteChanged(String edition, String place, String number, String? text) async {
    for (final e in _waiting.values.toList()) {
      if (!e.verified || e.kind != translationKind) continue;
      final covered = e.notes?.where((n) => n.edition == edition && n.at == place && n.note == number) ?? const [];
      final added =
          text != null &&
          e.notes != null &&
          covered.isEmpty &&
          e.place.split(':').first == place.split(':').first &&
          !e.notes!.any((n) => n.edition == edition && n.note == number) &&
          noteMarker.allMatches(e.shown ?? '').any((m) => m[1] == number) &&
          (await emptyNote(_db!, e.editionId, 0, 0, number))?.editionId == edition;
      if (added || covered.any((n) => n.text != text)) {
        await _store!.save(e.kind, e.editionId, e.place, base: e.baseText, text: e.text);
      }
    }
  }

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
  }) => saveAt(kind, editionId, '$surah:$ayah', part: part, base: base, text: text, verified: verified, print: print);

  /// [save] for the passage at [place] ('2:255', 'bukhari:12').
  Future<void> saveAt(
    String kind,
    String editionId,
    String place, {
    String part = '',
    required String? base,
    required String? text,
    bool verified = false,
    String? print,
  }) async {
    final s = _store;
    if (s == null) return;
    if (print != null && print.isNotEmpty) await s.setPrint(editionId, print);
    await s.save(
      kind,
      editionId,
      place,
      part: part,
      base: base,
      text: text,
      verified: verified,
      print: print,
      notes: verified && kind == translationKind ? await _shownNotes(editionId, place, text ?? base ?? '') : const [],
    );
    if (kind == noteKind) await _noteChanged(editionId, place, part, text ?? base);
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
    String place, {
    String part = '',
    required String? base,
    required String draft,
  }) async => _store?.saveDraft(kind, editionId, place, part: part, base: base, draft: draft);

  Future<void> clearDraft(String kind, String editionId, String place, [String part = '']) async =>
      _store?.clearDraft(kind, editionId, place, part: part);

  /// Back to the app's own text.
  Future<void> undo(String kind, String editionId, String place, [String part = '']) async {
    final s = _store, e = waitingAt(kind, editionId, place, part);
    if (s == null) return;
    await s.undo(kind, editionId, place, part: part);
    if (kind == noteKind && e != null) await _noteChanged(editionId, e.place, part, e.baseText);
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
