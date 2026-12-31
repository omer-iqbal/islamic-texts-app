import 'package:sqflite/sqflite.dart';

import '../edits/overlay.dart';
import '../content.dart';
import '../mushaf_choice/edition.dart';
import '../notes/editions.dart';
import '../notes/print_pages.dart';
import '../notes/verse_groups.dart';
import '../verse.dart';

export '../notes/editions.dart' show TranslationInfo;

/// Divisions of the Quran into reading units, for the Contextual reading
/// view (code/docs/contextual-reading.md). A division is data: the tables
/// division, division_unit and division_unit_name, written by
/// 11_divisions.py. The view lists the divisions of no particular mushaf
/// (today ruku); each mushaf's juz are divisions too, but not reading units.
/// Other scholars' divisions are added there, not here.
class Division {
  Division(this.id, this.name, this.unitName);
  final String id, name;

  /// What one unit is called: 'Ruku' gives 'Ruku 12'.
  final String unitName;
  final List<DivisionUnit> units = [];

  /// The unit that holds the ayah at [index] (0..6235, see [AyahIndex]).
  DivisionUnit unitAt(int index) {
    var lo = 0, hi = units.length - 1;
    while (lo < hi) {
      final mid = (lo + hi + 1) ~/ 2;
      if (units[mid].first <= index) {
        lo = mid;
      } else {
        hi = mid - 1;
      }
    }
    return units[lo];
  }

  /// The unit with number [seq] (1..n), or null.
  DivisionUnit? unit(int seq) => seq >= 1 && seq <= units.length ? units[seq - 1] : null;
}

/// One unit of a division: ayahs [first]..[last], as indices into the whole Quran.
class DivisionUnit {
  DivisionUnit(this.division, this.seq, this.first, this.last, this.title);
  final Division division;
  final int seq, first, last;

  /// The scholar's heading for the unit, if the division gives one.
  final String? title;

  int get length => last - first + 1;

  /// 'ruku:12': how other screens (the study plans) name a unit.
  String get key => '${division.id}:$seq';

  /// 'Ruku 12'.
  String get label => '${division.unitName} $seq';
}

/// English labels of the unit codes in division.name (the interface language is parked).
const _labels = {'ruku': 'Ruku', 'juz': 'Juz', 'hizb_quarter': 'Hizb quarter'};

/// What one unit of code [code] is called: 'ruku' gives 'Ruku', 'section' gives 'Section'.
String divisionLabel(String code) =>
    _labels[code] ?? (code.isEmpty ? code : '${code[0].toUpperCase()}${code.substring(1).replaceAll('_', ' ')}');

/// Whether a basmala stands before surah [surah]'s first ayah in the
/// Contextual view: not before al-Fatiha (its first ayah is the basmala)
/// nor before at-Tawbah (it has none).
bool basmalaBefore(int surah) => surah != 1 && surah != 9;

/// A unit key ('ruku:12') split into division id and number, or null.
(String, int)? parseUnitKey(String key) {
  final colon = key.lastIndexOf(':');
  final seq = colon < 1 ? null : int.tryParse(key.substring(colon + 1));
  return seq == null ? null : (key.substring(0, colon), seq);
}

/// One ayah as the Contextual view shows it: its words, the end-of-ayah
/// mark, and the chosen translations by translation id. [edition] is the
/// mushaf whose script the words are in (and so the font that draws them).
class ContextAyah {
  const ContextAyah(
    this.surah,
    this.ayah,
    this.words,
    this.end,
    this.translations, {
    this.pages = const {},
    this.groups = const {},
    this.edition = MushafEdition.madinah,
  });
  final MushafEdition edition;
  final int surah, ayah;
  final List<String> words;
  final String end;
  final Map<String, String> translations;

  /// By translation: the page of its print on which the ayah starts, where that is known.
  final Map<String, String> pages;

  /// By translation: the surah's verses that its print sets together, where it does.
  final Map<String, SurahGroups> groups;
  String get key => '$surah:$ayah';
}

/// What the Contextual view reads. [SqlContextSource] reads content.sqlite.
abstract class ContextSource {
  List<Surah> get surahs;

  /// content.sqlite, where a translation's note markers find their notes.
  DatabaseExecutor get db;
  AyahIndex get index;
  Future<List<Division>> divisions();
  Future<List<TranslationInfo>> translations();

  /// The ayahs of [unit], in [edition]'s script (IndoPak: the Indopak Nastaleeq text).
  Future<List<ContextAyah>> ayahs(
    DivisionUnit unit,
    List<String> translationIds, [
    MushafEdition edition = MushafEdition.madinah,
  ]);

  /// The ayahs at indices [first]..[last], as [ayahs] gives a unit's.
  Future<List<ContextAyah>> between(int first, int last, List<String> translationIds, MushafEdition edition);

  /// The basmala shown before a surah: al-Fatiha's first ayah (1:1), in
  /// [edition]'s script, with its translations.
  Future<ContextAyah> basmala(List<String> translationIds, [MushafEdition edition = MushafEdition.madinah]);

  /// The first ayah on page [page] of [edition]'s mushaf, as an index.
  Future<int?> firstAyahOfPage(int page, [MushafEdition edition = MushafEdition.madinah]);

  /// The first ayah of each juz of [edition]'s mushaf, as indices: each mushaf has its own.
  Future<List<int>> juzStarts([MushafEdition edition = MushafEdition.madinah]);

  /// The source for [content], made once.
  static ContextSource of(Content content) => _sources[content] ??= SqlContextSource(content.db, content.surahs);
  static final _sources = Expando<ContextSource>();
}

class SqlContextSource implements ContextSource {
  SqlContextSource(this.db, this.surahs);
  @override
  final DatabaseExecutor db;
  @override
  final List<Surah> surahs;
  @override
  late final AyahIndex index = AyahIndex(surahs);
  Future<List<Division>>? _divisions;
  Future<List<TranslationInfo>>? _translations;

  @override
  Future<List<Division>> divisions() => _divisions ??= () async {
    final byId = <String, Division>{
      for (final r in await db.rawQuery('SELECT division_id, name FROM division WHERE mushaf_id IS NULL ORDER BY sort'))
        r['division_id'] as String: Division(
          r['division_id'] as String,
          divisionLabel(r['name'] as String),
          divisionLabel(r['name'] as String),
        ),
    };
    for (final r in await db.rawQuery(
      'SELECT u.division_id, u.seq, u.first_surah_no, u.first_ayah_no, u.last_surah_no, u.last_ayah_no, n.name title '
      'FROM division d JOIN division_unit u USING (division_id) LEFT JOIN division_unit_name n '
      "ON n.division_id = u.division_id AND n.seq = u.seq AND n.language = 'en' "
      'WHERE d.mushaf_id IS NULL ORDER BY u.division_id, u.seq',
    )) {
      final d = byId[r['division_id']];
      if (d == null) continue;
      d.units.add(
        DivisionUnit(
          d,
          r['seq'] as int,
          index.of(r['first_surah_no'] as int, r['first_ayah_no'] as int),
          index.of(r['last_surah_no'] as int, r['last_ayah_no'] as int),
          r['title'] as String?,
        ),
      );
    }
    return [
      for (final d in byId.values)
        if (d.units.isNotEmpty) d,
    ];
  }();

  final _juzStarts = <MushafEdition, Future<List<int>>>{};

  @override
  Future<List<int>> juzStarts([MushafEdition edition = MushafEdition.madinah]) => _juzStarts[edition] ??= () async {
    return [
      for (final r in await db.rawQuery(
        'SELECT u.first_surah_no s, u.first_ayah_no a FROM division d JOIN division_unit u USING (division_id) '
        "WHERE d.mushaf_id = ? AND d.name = 'juz' ORDER BY u.seq",
        [edition.name],
      ))
        index.of(r['s'] as int, r['a'] as int),
    ];
  }();

  @override
  Future<List<TranslationInfo>> translations() => _translations ??= loadTranslations(db);

  /// SQL for the ayahs [first]..[last] of a unit, with its arguments.
  (String, List<Object>) _range(int first, int last) {
    final (s1, a1) = index.at(first);
    final (s2, a2) = index.at(last);
    return s1 == s2
        ? ('surah_no = ? AND ayah_no BETWEEN ? AND ?', [s1, a1, a2])
        : (
            '((surah_no = ? AND ayah_no >= ?) OR (surah_no > ? AND surah_no < ?) OR (surah_no = ? AND ayah_no <= ?))',
            [s1, a1, s1, s2, s2, a2],
          );
  }

  @override
  Future<List<ContextAyah>> ayahs(
    DivisionUnit unit,
    List<String> translationIds, [
    MushafEdition edition = MushafEdition.madinah,
  ]) => between(unit.first, unit.last, translationIds, edition);

  @override
  Future<ContextAyah> basmala(List<String> translationIds, [MushafEdition edition = MushafEdition.madinah]) async =>
      (await between(0, 0, translationIds, edition)).single;

  @override
  Future<List<ContextAyah>> between(int first, int last, List<String> translationIds, MushafEdition edition) async {
    final (where, args) = _range(first, last);
    final (s1, a1) = index.at(first);
    final (s2, a2) = index.at(last);
    final words = <String, List<String>>{}, ends = <String, String>{};
    // Word ids run in reading order: the unit's words are one range of ids, from its first ayah's first word
    // to its last ayah's end marker, in the mushaf's own spelling.
    for (final r in await db.rawQuery(
      'SELECT w.surah_no, w.ayah_no, w.kind, m.text FROM mushaf_word m JOIN word w USING (word_id) '
      'WHERE m.mushaf_id = ? AND m.word_id BETWEEN '
      '(SELECT word_id FROM word WHERE surah_no = ? AND ayah_no = ? AND word_position = 1) AND '
      '(SELECT max(word_id) FROM word WHERE surah_no = ? AND ayah_no = ?) ORDER BY m.word_id',
      [edition.name, s1, a1, s2, a2],
    )) {
      final key = '${r['surah_no']}:${r['ayah_no']}';
      if (r['kind'] == 'ayah_end') {
        ends[key] = r['text'] as String;
      } else {
        (words[key] ??= []).add(r['text'] as String);
      }
    }
    final texts = <String, Map<String, String>>{};
    if (translationIds.isNotEmpty) {
      final marks = List.filled(translationIds.length, '?').join(',');
      for (final r in await db.rawQuery(
        'SELECT edition_id, surah_no, ayah_no, text FROM quran_translation_text WHERE $where AND edition_id IN ($marks)',
        [...args, ...translationIds],
      )) {
        final (s, a, e) = (r['surah_no'] as int, r['ayah_no'] as int, r['edition_id'] as String);
        (texts['$s:$a'] ??= {})[e] = Edits.current.translation(e, s, a, r['text'] as String);
      }
    }
    final pages = translationIds.isEmpty ? const <(String, int, int), String>{} : await printPages(db, where, args);
    final groups = {
      if (translationIds.isNotEmpty)
        for (var s = s1; s <= s2; s++) s: await verseGroups(db, s),
    };
    return [
      for (var i = first; i <= last; i++)
        if (index.at(i) case (final s, final a))
          ContextAyah(
            s,
            a,
            words['$s:$a'] ?? const [],
            ends['$s:$a'] ?? '',
            texts['$s:$a'] ?? const {},
            pages: {for (final id in translationIds) id: ?pages[(id, s, a)]},
            groups: groups[s] ?? const {},
            edition: edition,
          ),
    ];
  }

  @override
  Future<int?> firstAyahOfPage(int page, [MushafEdition edition = MushafEdition.madinah]) async {
    final r = await db.rawQuery(
      'SELECT w.surah_no, w.ayah_no FROM mushaf_word m JOIN word w USING (word_id) '
      'WHERE m.mushaf_id = ? AND m.page = ? ORDER BY m.word_id LIMIT 1',
      [edition.name, page],
    );
    return r.isEmpty ? null : index.of(r.first['surah_no'] as int, r.first['ayah_no'] as int);
  }
}
