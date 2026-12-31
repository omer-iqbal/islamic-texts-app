import 'dart:async';

import 'edits/overlay.dart';

import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart' show visibleForTesting;
import 'package:flutter/services.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite/sqflite.dart';

import 'lookup.dart';
import 'mushaf_choice/edition.dart';
import 'notes/editions.dart';
import 'notes/print_pages.dart';
import 'notes/verse_groups.dart';
import 'perf.dart';

class Surah {
  const Surah(this.id, this.ayahCount, this.meccan, this.startPage, this.nameAr, this.nameLatin, this.nameEn);

  /// [startPage]: the page the surah starts on in the Madinah mushaf ([Content.startPage] gives any mushaf's).
  final int id, ayahCount, startPage;
  final bool meccan;
  final String nameAr, nameLatin, nameEn;
}

class PageWord {
  const PageWord(this.key, this.glyph, this.surah, this.ayah, this.isEnd);

  /// What draws the word: its V1 glyph code (Madinah, page font) or its
  /// IndoPak text (the IndoPak font).
  final String key, glyph;
  final int surah, ayah;
  final bool isEnd;
  String get ayahKey => '$surah:$ayah';
}

class PageLine {
  PageLine(this.line, this.type, this.centered, this.surah);
  final int line;
  final String type; // ayah | surah_name | basmallah
  final bool centered;
  final int? surah;
  final List<PageWord> words = [];
}

class PageData {
  PageData(this.page, this.lines, this.juz, this.surah, {this.edition = MushafEdition.madinah});
  final int page;
  final List<PageLine> lines;
  final int juz, surah;
  final MushafEdition edition;
}

class VerseWord {
  const VerseWord(this.key, this.text, this.isEnd);
  final String key, text;
  final bool isEnd;

  /// The word's place in its ayah (word.word_position): the n of a matching tag.
  int get position => int.parse(key.substring(key.lastIndexOf(':') + 1));
}

class VerseTranslation {
  const VerseTranslation(this.id, this.translator, this.language, this.rtl, this.text, {this.page, this.groups});
  final String id, translator, language, text;
  final bool rtl;

  /// The pages of the edition's print on which it stands, where they are known (PageSpan).
  final String? page;

  /// The surah's verses that the print sets together, where it does.
  final SurahGroups? groups;
}

class VerseData {
  const VerseData(
    this.surah,
    this.ayah,
    this.page,
    this.words,
    this.translations, {
    this.edition = MushafEdition.madinah,
  });
  final int surah, ayah, page; // page: in [edition]
  final MushafEdition edition; // whose script [words] are in
  final List<VerseWord> words;
  final List<VerseTranslation> translations;
}

class Segment {
  const Segment(
    this.type,
    this.formAr,
    this.pos,
    this.posLabel,
    this.features,
    this.lemmaAr,
    this.rootAr, {
    this.rootBw,
    this.codes = '',
  });
  final String type, formAr, pos, posLabel;
  final List<String> features; // in words
  final String? lemmaAr, rootAr, rootBw;
  final String codes; // the features as the analysis gives them: "STEM|POS:V|IMPF|(IV)"
}

class WordData {
  const WordData(this.key, this.text, this.segments, this.roots, {this.note});
  final String key, text;
  final List<Segment> segments;
  final List<(String bw, String ar, String source, bool primary)> roots;
  final String? note; // where the analysis comes from, for words outside the Quran
}

/// The numbering a collection is cited by: Muslim by Abd al-Baqi's numbers; Bukhari and the
/// Sunan by the number printed at each hadith (the same as sunnah.com's).
String hadithNumberScheme(String collection) => collection == 'muslim' ? 'abd_al_baqi' : 'print_number';

/// The number a hadith's header shows, from its [refs] (scheme, value) in order: only the print's
/// own numbers (the user, 2026-12-23): the printed numbers of [hadithNumberScheme], all of them
/// where the print gives one hadith two or more ("408, 409": Bukhari, issue 99); for a Muslim
/// hadith whose print gives no Abd al-Baqi number, the printed number in its book, labelled;
/// empty when the print has none.
String hadithDisplayNumber(String collection, List<(String, String)> refs) {
  String all(String scheme) => [
    for (final r in refs)
      if (r.$1 == scheme && r.$2.isNotEmpty) r.$2,
  ].join(', ');
  final printed = all(hadithNumberScheme(collection));
  if (printed.isNotEmpty) return printed;
  final inBook = all('print_number');
  return collection == 'muslim' && inBook.isNotEmpty ? 'in book $inBook' : inBook;
}

/// What the header's number was corrected from (issue 97), from [refs] (scheme, value, note): the right
/// number, how it was found, and the number the copy has there (kept, so that a reference by either
/// finds the hadith: [hadithKeysByNumber]); empty where it was not corrected.
String hadithNumberNote(String collection, List<(String, String, String?)> refs) {
  const mark = 'corrected: ';
  final scheme = hadithNumberScheme(collection);
  final right = refs.where((r) => r.$1 == scheme && (r.$3 ?? '').startsWith(mark)).firstOrNull;
  final copy = refs.where((r) => r.$1 == '${scheme}_copy').firstOrNull;
  if (right == null || copy == null) return '';
  final where = copy.$3 ?? 'The copy';
  final had = copy.$2 == 'none' ? '$where.' : '$where: ${copy.$2}.';
  return 'Number corrected to ${right.$2}: ${right.$3!.substring(mark.length)}. $had';
}

/// A print's text as the app shows it: the Quran markers the digitisation added (Shamela's
/// @QB@ and @QE@, not printed in the book) hidden. The stored text keeps them.
String hidePrintMarks(String text) =>
    text.contains('@Q') ? text.replaceAll(RegExp(r'@Q[BE]@'), ' ').replaceAll(RegExp(r'\s+'), ' ').trim() : text;

/// A word key of a hadith token: the hadith key, `#` and the position, e.g. "bukhari:1#5".
bool isHadithWord(String key) => key.contains('#');

class HadithCollection {
  const HadithCollection(this.id, this.nameAr, this.nameEn);
  final String id, nameAr, nameEn;
}

/// The footnote marks the headings of [collection]'s books or chapters ([kind] 'book' or 'chapter') cite
/// (hadith_heading_note, Musnad Ahmad's; issue 127): book_no or chapter_no -> its marks in the order it cites
/// them; only [number]'s where given; none in a build without the table.
Future<Map<int, List<String>>> headingMarks(DatabaseExecutor h, String collection, String kind, {int? number}) async {
  final has = await h.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hadith_heading_note'");
  if (has.isEmpty) return const {};
  final out = <int, List<String>>{};
  for (final r in await h.rawQuery(
    'SELECT number, mark FROM hadith_heading_note WHERE collection = ? AND kind = ? '
    '${number == null ? '' : 'AND number = ? '}ORDER BY number, seq',
    [collection, kind, ?number],
  )) {
    out.putIfAbsent(r['number'] as int, () => []).add(r['mark'] as String);
  }
  return out;
}

class HadithBook {
  const HadithBook(
    this.bookNo,
    this.number,
    this.titleAr,
    this.titleEn,
    this.count,
    this.first,
    this.last, {
    this.marks = const [],
  });
  final int bookNo, count;

  /// The footnote marks its heading cites ([headingMarks]): the list leaves them out.
  final List<String> marks;
  final String? number, titleEn, first, last; // first, last: the book's first and last hadith numbers
  final String titleAr;
}

class HadithWord {
  const HadithWord(this.position, this.text, this.pre, this.post, this.part, this.analysis, [String? printed])
    : printed = printed ?? text;
  final int position;

  /// [text] has the vowels of the sources (Sanadset, sunnah.com), not the print's; [printed] is the
  /// word as the print has it, shown by default.
  final String text, pre, post, printed;
  final String? part; // isnad, matn, or null when unknown
  final int? analysis; // hadith_analysis.id; null when the word has no analysis
  bool get isIsnad => part == 'isnad';
  String shown({required bool vowels}) => vowels ? text : printed;

  /// One word of hadith_text.words: text, pre, post, part (i, m or empty), analysis id and the
  /// print's form (empty when it is text), by tabs.
  static HadithWord parse(int position, String line) {
    final f = line.split('\t');
    return HadithWord(
      position,
      f[0],
      f[1],
      f[2],
      switch (f[3]) {
        'i' => 'isnad',
        'm' => 'matn',
        _ => null,
      },
      f[4].isEmpty ? null : int.parse(f[4]),
      f.length > 5 && f[5].isNotEmpty ? f[5] : null,
    );
  }
}

/// An English text of a hadith, exactly as its source has it, under the source's own number.
class HadithEnglish {
  const HadithEnglish(this.translator, this.sunnahNumber, this.text, this.same, {this.placed = true});
  final String translator, sunnahNumber, text;

  /// The share of its Arabic record that is the same as this hadith (h01's placement); null when
  /// the record has no Arabic to compare.
  final double? same;

  /// Whether the database says how it was placed (an older one does not).
  final bool placed;

  /// Less than half the same, or no Arabic to compare: shown with a mark (the user, 2026-12-23).
  bool get doubtful => placed && (same == null || same! < 0.5);

  /// The text with a final full stop where it has no closing punctuation: a display rule.
  String get shown {
    final t = text.trimRight();
    return t.isEmpty || RegExp('[.?!:;\u2026]["\'\u201D\u2019)\\]]*\$').hasMatch(t) ? t : '$t.';
  }
}

class HadithData {
  const HadithData({
    required this.key,
    required this.collection,
    required this.number,
    required this.chapterTitle,
    required this.chapterIntro,
    required this.firstInChapter,
    required this.words,
    required this.refs,
    required this.english,
    this.chapterMargin = '',
    this.numberNote = '',
    this.chapterMarks = const [],
  });
  final String key, collection, number, chapterTitle, chapterIntro;

  /// The footnote marks [chapterTitle] cites ([headingMarks]): drawn raised, their notes in the editors' notes.
  final List<String> chapterMarks;

  /// Where [number] was corrected, what the copy has there ([hadithNumberNote]; issue 97).
  final String numberNote;

  /// A heading the print gives only in its notes, not its text (the OpenITI copy's words; issue 98).
  final String chapterMargin;
  final bool firstInChapter;
  final List<HadithWord> words;
  final List<(String scheme, String value)> refs;
  final List<HadithEnglish> english;
  List<String> get wordKeys => [for (final w in words) '$key#${w.position}'];
}

class LaneEntry {
  const LaneEntry(this.rootAr, this.sourceRef, this.page, this.segments);
  final String rootAr, sourceRef;
  final String? page;
  final List<(int id, String? headword, String html)> segments;
}

/// The Lane passage that explains one word stem (script 07, lane_word_link),
/// or a passage it refers to ("see the next paragraph", "see 1": lane_passage_ref).
class LanePassage {
  const LanePassage(
    this.id,
    this.rootAr,
    this.page,
    this.html,
    this.rule, {
    this.refKind,
    this.refLabel = '',
    this.sense,
  });
  final int id;
  final String rootAr;
  final String? page;
  final String html;
  final String rule; // verb_form, verb_headword, headword, listed_in_text, participle_verb_form, headword_letters, in_passage_text, override (reviewed by hand); '' for a copy
  final String? refKind; // next, previous, form, word, form_art, word_art: set when copied by a reference
  final String refLabel; // the form number or the Arabic word Lane wrote
  final String? sense; // Lane's sense label (A2) a reviewed link opens the passage at (script 07); null: its start

  bool get lettersOnly => rule == 'headword_letters';
  bool get mentionOnly => rule == 'in_passage_text';
  bool get listedIn => rule == 'listed_in_text';
  bool get isCopy => refKind != null;
}

/// The read-only content databases, copied out of the APK on first launch
/// (sqlite cannot read inside the APK). Lane is a separate file, copied in
/// the background after the surah list is on screen.
class Content {
  Content._(this.db, this.prefs, this._dir, this._laneHash, this._hadithHash, [this._tafsirHash, this._commentaryHash]);

  /// A content database for widget tests: no Lane file, and no hadith file unless [hadith] is given.
  @visibleForTesting
  static Future<Content> forTest(
    Database db,
    SharedPreferences prefs,
    List<Surah> surahs, {
    Database? hadith,
    Database? tafsir,
    Database? commentary,
    List<HadithCollection> collections = const [],
  }) async {
    final c = Content._(db, prefs, '', null, null);
    if (hadith != null) c._hadith = Future.value(hadith);
    c._tafsir = Future.value(tafsir);
    c._commentary = Future.value(commentary);
    c.files = {if (tafsir != null) 'tafsir.sqlite', if (commentary != null) 'commentary.sqlite'};
    c.surahs = surahs;
    c.collections = collections;
    await c._loadBasmala();
    return c;
  }

  final Database db;
  final SharedPreferences prefs;
  final String _dir;
  final String? _laneHash, _hadithHash, _tafsirHash, _commentaryHash;
  Future<Database?>? _lane;
  Future<Database?>? _hadith;
  Future<Database?>? _tafsir;
  Future<Database?>? _commentary;
  final Map<String, List<HadithWord>> _hadithWords = {};
  bool? _hadithPlaced; // the hadith database has hadith_translation_place (an older one has not)
  bool? _hadithRefNotes; // its hadith_ref has the note column (a test's may not)
  Map<String, String>? _labels;
  late final List<HadithCollection> collections;

  /// The database files of this build (tafsir.sqlite, commentary.sqlite, rijal.sqlite...): what the Library
  /// offers, known without opening them (the first opening copies a file out of the APK).
  Set<String> files = const {};
  late final List<Surah> surahs;
  late final List<String> _basmala;
  List<String> _indopakBasmala = const [];
  final Map<MushafEdition, Map<int, int>> _surahPage = {};
  final Map<MushafEdition, Map<int, PageData>> _pages = {};

  static Future<Content> open() async {
    final sw = Stopwatch()..start();
    final prefs = await SharedPreferences.getInstance();
    final manifest = jsonDecode(await rootBundle.loadString('assets/bundle.json')) as Map<String, dynamic>;
    final outputs = (manifest['outputs'] as Map).cast<String, String>();
    final dir = await getDatabasesPath();
    final path = await _ensureCopied('content.sqlite', outputs['content.sqlite'], dir, prefs);
    final db = await openDatabase(path, readOnly: true, singleInstance: true);
    final c = Content._(
      db,
      prefs,
      dir,
      outputs['lane.sqlite'],
      outputs['hadith.sqlite'],
      outputs['tafsir.sqlite'],
      outputs['commentary.sqlite'],
    )..files = outputs.keys.toSet();
    await c._loadCommon();
    Perf.log('content_open', sw.elapsedMilliseconds);
    return c;
  }

  static Future<String> _ensureCopied(String name, String? hash, String dir, SharedPreferences prefs) async {
    final path = p.join(dir, name);
    if (hash != null && prefs.getString('copied:$name') == hash && File(path).existsSync()) return path;
    final sw = Stopwatch()..start();
    await Directory(dir).create(recursive: true);
    final data = await rootBundle.load('assets/$name');
    final tmp = File('$path.tmp');
    await tmp.writeAsBytes(data.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes), flush: true);
    await tmp.rename(path);
    await prefs.setString('copied:$name', hash ?? '');
    Perf.log('first_launch_copy_$name', sw.elapsedMilliseconds);
    return path;
  }

  Future<void> _loadCommon() async {
    final names = <int, Map<String, String>>{};
    for (final r in await db.rawQuery('SELECT surah_no, name, language FROM surah_name WHERE is_primary = 1')) {
      names.putIfAbsent(r['surah_no'] as int, () => {})[r['language'] as String] = r['name'] as String;
    }
    final madinah = await _surahPages(MushafEdition.madinah);
    surahs = [
      for (final r in await db.rawQuery('SELECT surah_no, ayah_count, revelation_type FROM surah ORDER BY surah_no'))
        Surah(
          r['surah_no'] as int,
          r['ayah_count'] as int,
          r['revelation_type'] == 'meccan',
          madinah[r['surah_no']] ?? 1,
          names[r['surah_no']]?['ar'] ?? '',
          names[r['surah_no']]?['ar-Latn'] ?? '',
          names[r['surah_no']]?['en'] ?? '',
        ),
    ];
    final hasCollections = (await db.rawQuery(
      "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hadith_collection'",
    )).isNotEmpty;
    collections = [
      if (hasCollections)
        for (final r in await db.rawQuery('SELECT id, name_ar, name_en FROM hadith_collection ORDER BY death_ah'))
          HadithCollection(r['id'] as String, r['name_ar'] as String, r['name_en'] as String),
    ];
    await _loadBasmala();
  }

  /// The basmala (al-Fatiha's first ayah) in mushaf [e]: its words' rows of mushaf_word.
  Future<List<Map<String, Object?>>> _basmalaWords(MushafEdition e) => db.rawQuery(
    'SELECT m.text, m.glyph FROM word w JOIN mushaf_word m ON m.mushaf_id = ? AND m.word_id = w.word_id '
    "WHERE w.surah_no = 1 AND w.ayah_no = 1 AND w.kind = 'word' ORDER BY w.word_position",
    [e.name],
  );

  /// The page each surah starts on in mushaf [e]: the page of its first word.
  Future<Map<int, int>> _surahPages(MushafEdition e) async => _surahPage[e] ??= {
    for (final r in await db.rawQuery(
      'SELECT s.surah_no, m.page FROM surah s JOIN word w ON w.surah_no = s.surah_no AND w.ayah_no = 1 '
      'AND w.word_position = 1 JOIN mushaf_word m ON m.mushaf_id = ? AND m.word_id = w.word_id',
      [e.name],
    ))
      r['surah_no'] as int: r['page'] as int,
  };

  Future<void> _loadBasmala() async {
    _basmala = [for (final r in await _basmalaWords(MushafEdition.madinah)) r['glyph'] as String];
    _indopakBasmala = [for (final r in await _basmalaWords(MushafEdition.indopak)) r['text'] as String];
    for (final e in MushafEdition.values) {
      await _surahPages(e);
    }
  }

  /// The mushaf the reader chose (Settings.mushaf, the same preference).
  MushafEdition get edition => MushafEdition.fromName(prefs.getString('mushaf')) ?? MushafEdition.madinah;

  /// Glyphs of the basmala, drawn with page 1's font.
  List<String> get basmalaGlyphs => _basmala;

  /// The basmala's words in the IndoPak spelling, drawn with the IndoPak font.
  List<String> get indopakBasmala => _indopakBasmala;

  /// The basmala as Unicode text in [e]'s spelling (KFGQPC Hafs text or IndoPak text), for previews.
  Future<String> basmalaText(MushafEdition e) async {
    if (e == MushafEdition.indopak) return _indopakBasmala.join(' ');
    return (await _basmalaWords(e)).map((r) => r['text'] as String).join(' ');
  }

  // Each method below works on the mushaf chosen in Settings, or on [e] when a caller passes one
  // (a study plan keeps its own mushaf, whatever the setting says later).

  /// The page surah [s] starts on.
  int startPage(Surah s, [MushafEdition? e]) => _surahPage[e ?? edition]?[s.id] ?? s.startPage;

  /// The last page read (each mushaf keeps its own).
  int? get lastPage => prefs.getInt(_lastPageKey(edition));
  void saveLastPage(int page, [MushafEdition? e]) => prefs.setInt(_lastPageKey(e ?? edition), page);
  static String _lastPageKey(MushafEdition e) => e == MushafEdition.indopak ? 'last_page_indopak' : 'last_page';

  PageData? cachedPage(int page, [MushafEdition? e]) => _pages[e ?? edition]?[page];

  /// Page [page]: its lines and the words on each.
  Future<PageData> page(int page, [MushafEdition? edition]) async {
    final e = edition ?? this.edition;
    final cache = _pages.putIfAbsent(e, () => {});
    final hit = cache[page];
    if (hit != null) return hit;
    final data = await _page(page, e);
    if (cache.length > 40) cache.remove(cache.keys.first);
    return cache[page] = data;
  }

  /// Page [page] of mushaf [e]: its lines (mushaf_line) and its words (mushaf_word), each drawn by its glyph
  /// code in the page's font (Madinah) or by its text (IndoPak).
  Future<PageData> _page(int page, MushafEdition e) async {
    final lines = [
      for (final r in await db.rawQuery(
        'SELECT line, line_type, is_centered, surah_no FROM mushaf_line WHERE mushaf_id = ? AND page = ? ORDER BY line',
        [e.name, page],
      ))
        PageLine(r['line'] as int, r['line_type'] as String, r['is_centered'] == 1, r['surah_no'] as int?),
    ];
    final byLine = {for (final l in lines) l.line: l};
    int? firstSurah, firstAyah;
    for (final r in await db.rawQuery(
      'SELECT w.surah_no, w.ayah_no, w.word_position, w.kind, m.line, m.text, m.glyph FROM mushaf_word m '
      'JOIN word w USING (word_id) WHERE m.mushaf_id = ? AND m.page = ? ORDER BY m.line, m.word_id',
      [e.name, page],
    )) {
      final surah = r['surah_no'] as int, ayah = r['ayah_no'] as int;
      firstSurah ??= surah;
      firstAyah ??= ayah;
      byLine[r['line'] as int]!.words.add(
        PageWord(
          '$surah:$ayah:${r['word_position']}',
          (r['glyph'] ?? r['text']) as String,
          surah,
          ayah,
          r['kind'] == 'ayah_end',
        ),
      );
    }
    return PageData(page, lines, await _juzOf(firstSurah ?? 1, firstAyah ?? 1, e), firstSurah ?? 1, edition: e);
  }

  /// The juz (para) a page belongs to: the unit of mushaf [e]'s juz division that holds the page's
  /// first ayah ([surah]:[ayah]). Each mushaf has its own juz (seven IndoPak paras start elsewhere).
  Future<int> _juzOf(int surah, int ayah, MushafEdition e) async {
    final r = await db.rawQuery(
      'SELECT u.seq FROM division d JOIN division_unit u USING (division_id) '
      "WHERE d.mushaf_id = ? AND d.name = 'juz' AND (u.first_surah_no < ? OR "
      '(u.first_surah_no = ? AND u.first_ayah_no <= ?)) ORDER BY u.seq DESC LIMIT 1',
      [e.name, surah, surah, ayah],
    );
    return r.isEmpty ? 1 : r.first['seq'] as int;
  }

  /// The page ayah [surah]:[ayah] starts on; 0 if there is no such ayah.
  Future<int> pageOfAyah(int surah, int ayah, [MushafEdition? e]) async {
    final r = await db.rawQuery(
      'SELECT m.page FROM word w JOIN mushaf_word m ON m.mushaf_id = ? AND m.word_id = w.word_id '
      'WHERE w.surah_no = ? AND w.ayah_no = ? AND w.word_position = 1',
      [(e ?? edition).name, surah, ayah],
    );
    return r.isEmpty ? 0 : r.first['page'] as int? ?? 0;
  }

  Future<List<TranslationInfo>>? _translations;

  /// The translations a reader can choose (notes/editions.dart), read once.
  Future<List<TranslationInfo>> translations() => _translations ??= loadTranslations(db);

  /// One ayah, with every translation of it, in the script of [edition] (default: the reader's mushaf), with its page in that mushaf.
  Future<VerseData> verse(int surah, int ayah, [MushafEdition? edition]) async {
    final e = edition ?? this.edition;
    final words = [
      for (final r in await db.rawQuery(
        'SELECT w.word_position, w.kind, m.text FROM word w JOIN mushaf_word m '
        'ON m.mushaf_id = ? AND m.word_id = w.word_id WHERE w.surah_no = ? AND w.ayah_no = ? ORDER BY w.word_position',
        [e.name, surah, ayah],
      ))
        VerseWord('$surah:$ayah:${r['word_position']}', r['text'] as String, r['kind'] == 'ayah_end'),
    ];
    final infos = await this.translations();
    final texts = {
      for (final r in await db.rawQuery(
        'SELECT edition_id, text FROM quran_translation_text WHERE surah_no = ? AND ayah_no = ? '
        "AND edition_id IN (${List.filled(infos.length, '?').join(',')})",
        [surah, ayah, for (final t in infos) t.id],
      ))
        r['edition_id'] as String: Edits.current.translation(
          r['edition_id'] as String,
          surah,
          ayah,
          r['text'] as String,
        ),
    };
    final pages = await printPages(db, 'surah_no = ? AND ayah_no = ?', [surah, ayah]);
    final groups = await verseGroups(db, surah);
    final translations = [
      for (final t in infos)
        if (texts[t.id] case final text?)
          VerseTranslation(
            t.id,
            t.translator,
            t.language,
            t.rtl,
            text,
            page: pages[(t.id, surah, ayah)],
            groups: groups[t.id],
          ),
    ];
    return VerseData(surah, ayah, await pageOfAyah(surah, ayah, e), words, translations, edition: e);
  }

  Future<Map<String, String>> _qacLabels() async => _labels ??= {
    for (final r in await db.rawQuery('SELECT kind, code, label FROM qac_label'))
      '${r['kind']}:${r['code']}': r['label'] as String,
  };

  /// The id (word_id) of the Quran word [key] ('2:255:3'); null if there is none.
  Future<int?> wordId(String key) async {
    final p = key.split(':');
    if (p.length != 3) return null;
    final r = await db.rawQuery('SELECT word_id FROM word WHERE surah_no = ? AND ayah_no = ? AND word_position = ?', [
      for (final x in p) int.tryParse(x) ?? -1,
    ]);
    return r.isEmpty ? null : r.first['word_id'] as int;
  }

  /// A Quran word in the Madinah (KFGQPC Hafs) text, with its analysis; or a hadith token.
  Future<WordData> word(String key) async {
    if (isLookupWord(key)) {
      final (analysis, text) = splitLookupKey(key);
      return _analysisWord(key, text, analysis);
    }
    if (isHadithWord(key)) return _hadithWord(key);
    final id = await wordId(key);
    final w = (await db.rawQuery("SELECT text FROM mushaf_word WHERE mushaf_id = 'madinah' AND word_id = ?", [
      id,
    ])).first;
    final labels = await _qacLabels();
    final segments = [
      for (final r in await db.rawQuery(
        'SELECT m.segment_type, m.pos, m.form_ar, m.features, m.root_bw, l.lemma_ar, t.root_ar FROM morph m '
        'LEFT JOIN lemma l ON l.lemma_bw = m.lemma_bw LEFT JOIN root t ON t.root_bw = m.root_bw '
        'WHERE m.word_id = ? ORDER BY m.segment_no',
        [id],
      ))
        _segment(r, labels),
    ];
    final roots = [
      for (final r in await db.rawQuery(
        'SELECT w.root, t.root_ar, w.source, w.is_primary FROM word_root w LEFT JOIN root t ON t.root_bw = w.root '
        'WHERE w.word_id = ? ORDER BY w.is_primary DESC',
        [id],
      ))
        (r['root'] as String, (r['root_ar'] as String?) ?? '', r['source'] as String, r['is_primary'] == 1),
    ];
    return WordData(key, w['text'] as String, segments, roots);
  }

  static (String, int) _splitHadithWord(String key) {
    final i = key.lastIndexOf('#');
    return (key.substring(0, i), int.parse(key.substring(i + 1)));
  }

  /// The words of a hadith (hadith_text, packed by app_bundle.py), cached.
  Future<List<HadithWord>> _wordsOf(String hadithKey) async {
    final hit = _hadithWords[hadithKey];
    if (hit != null) return hit;
    final h = (await hadith())!;
    final r = await h.rawQuery('SELECT words FROM hadith_text WHERE hadith_key = ?', [hadithKey]);
    final packed = r.isEmpty ? '' : r.first['words'] as String;
    final lines = packed.isEmpty ? const <String>[] : packed.split('\n'); // a hadith with no words: none
    final words = [for (final (i, l) in lines.indexed) HadithWord.parse(i + 1, l)];
    if (_hadithWords.length > 20) _hadithWords.remove(_hadithWords.keys.first);
    return _hadithWords[hadithKey] = words;
  }

  Future<HadithWord?> _hadithToken(String key) async {
    final (hk, pos) = _splitHadithWord(key);
    final words = await _wordsOf(hk);
    return pos >= 1 && pos <= words.length ? words[pos - 1] : null;
  }

  /// A hadith token: its analysis (hadith_morph, script h02) is a Quran word's
  /// when the same vowelled form is in the Quran, else machine analysed.
  Future<WordData> _hadithWord(String key) async {
    final w = await _hadithToken(key);
    return _analysisWord(key, w?.text ?? '', w?.analysis);
  }

  /// A word read by one of hadith.sqlite's analyses: a hadith token's, or a looked-up word's (lookup.dart).
  Future<WordData> _analysisWord(String key, String text, int? analysis) async {
    final h = (await hadith())!;
    final labels = await _qacLabels();
    final a = analysis == null
        ? const <Map<String, Object?>>[]
        : await h.rawQuery('SELECT source, segments FROM hadith_analysis WHERE id = ?', [analysis]);
    final source = a.isEmpty ? null : a.first['source'] as String;
    final rows = [
      if (a.isNotEmpty)
        for (final line in (a.first['segments'] as String).split('\n'))
          if (line.split('\t') case [
            final type,
            final pos,
            final form,
            final lemma,
            final rootBw,
            final rootAr,
            final f,
          ])
            <String, Object?>{
              'segment_type': type,
              'pos': pos,
              'form_ar': form,
              'lemma_ar': lemma.isEmpty ? null : lemma,
              'root_bw': rootBw.isEmpty ? null : rootBw,
              'root_ar': rootAr.isEmpty ? null : rootAr,
              'features': f,
            },
    ];
    final segments = [for (final r in rows) _segment(r, labels)];
    final roots = [
      for (final r in rows)
        if (r['segment_type'] == 'STEM' && r['root_bw'] != null)
          (
            r['root_bw'] as String,
            (r['root_ar'] as String?) ?? '',
            source?.startsWith('quran_form') == true ? 'QAC' : 'analyser',
            true,
          ),
    ];
    final note = isLookupWord(key) ? '$lookupNote ${hadithSourceNote(source)}' : hadithSourceNote(source);
    return WordData(key, text, segments, roots, note: note);
  }

  /// What the word page says about where a hadith token's analysis comes from (h02's sources).
  static String hadithSourceNote(String? source) {
    if (source == null) return 'Not analysed: no analyser found a reading for this word.';
    if (source == 'quran_form') return 'Analysis from the Quranic Arabic Corpus: the same word form is in the Quran.';
    if (source == 'quran_form_caseless') {
      return 'Analysis from the Quranic Arabic Corpus: the same word, with another case ending, is in the Quran.';
    }
    if (source.startsWith('farahidi')) {
      return 'Machine analysed ($source, a port of AlKhalil Morpho Sys 2); not checked by hand.';
    }
    if (source.startsWith('lane_headword')) {
      return "Machine analysed: matched to a headword in Lane's Lexicon ($source); not checked by hand.";
    }
    if (source.startsWith('camel')) {
      return 'Machine analysed: CAMeL Tools and Qalsadi agree on the root ($source); not checked by hand.';
    }
    if (source.startsWith('narrator ')) {
      return "A name in the chain of narrators (marked by Sanadset). Lane's Lexicon explains words, not names, "
          'so there is no Lane link.';
    }
    if (source.startsWith('name ')) {
      return 'A name of a person, tribe or place, known by machine from the word before it (ibn, abu, banu, '
          "dhu ...) or from CAMeL Tools ($source); not checked by hand. Lane's Lexicon explains words, "
          'not names, so there is no Lane link.';
    }
    return 'Machine analysed ($source); not checked by hand.';
  }

  Segment _segment(Map<String, Object?> r, Map<String, String> labels) {
    final pos = r['pos'] as String;
    final feats = (r['features'] as String)
        .split('|')
        .where(
          (f) =>
              f.isNotEmpty &&
              !const {'STEM', 'PREFIX', 'SUFFIX'}.contains(f) &&
              !f.startsWith('POS:') &&
              !f.startsWith('LEM:') &&
              !f.startsWith('ROOT:'),
        )
        .toList();
    return Segment(
      r['segment_type'] as String,
      r['form_ar'] as String,
      pos,
      // a hadith clitic can bundle several parts of speech (wa + al: CONJ+DET)
      pos.split('+').map((p) => labels['pos:$p'] ?? p).join(' + '),
      featureLabels(feats, labels),
      r['lemma_ar'] as String?,
      r['root_ar'] as String?,
      rootBw: r['root_bw'] as String?,
      codes: r['features'] as String,
    );
  }

  /// QAC's feature codes in words. The label table has the simple codes; compound ones
  /// (ACT + PCPL, (IV), MOOD:SUBJ, PRON:3MP, SP:kaAn) and the analyser's person or number
  /// without gender (3, S) are put together from their parts.
  static List<String> featureLabels(List<String> feats, Map<String, String> labels) {
    String? person(String code) {
      final m = RegExp(r'^([123])?([MF])?([SDP])?$').firstMatch(code);
      if (m == null || code.isEmpty) return null;
      return [
        if (m[1] != null) const {'1': 'first person', '2': 'second person', '3': 'third person'}[m[1]]!,
        if (m[2] != null) m[2] == 'M' ? 'masculine' : 'feminine',
        if (m[3] != null) const {'S': 'singular', 'D': 'dual', 'P': 'plural'}[m[3]]!,
      ].join(' ');
    }

    String label(String f) {
      if (labels['feature:$f'] case final l?) return l;
      if (RegExp(r'^\(([IVX]+)\)$').firstMatch(f) case final m?) return labels['feature:${m[1]}'] ?? 'Form ${m[1]}';
      if (f.startsWith('MOOD:')) return labels['feature:${f.substring(5)}'] ?? f;
      if (f.startsWith('PRON:')) {
        final p = labels['feature:${f.substring(5)}'] ?? person(f.substring(5));
        return p == null ? f : 'pronoun: $p';
      }
      if (f.startsWith('SP:')) {
        const family = {'kaAn': 'k\u0101na', '<in~': 'inna', 'kaAd': 'k\u0101da'};
        final name = family[f.substring(3)];
        return name == null ? f : '$name and its sisters';
      }
      return person(f) ?? f;
    }

    final out = <String>[];
    final pcpl = feats.contains('PCPL');
    for (final f in feats) {
      if (pcpl && f == 'PCPL') continue;
      if (pcpl && (f == 'ACT' || f == 'PASS')) {
        out.add(labels['feature:$f PCPL'] ?? (f == 'ACT' ? 'Active participle' : 'Passive participle'));
        continue;
      }
      out.add(label(f));
    }
    if (pcpl && !feats.contains('ACT') && !feats.contains('PASS')) out.add('Participle');
    return out;
  }

  /// Copies Lane out of the APK once (in the background) and opens it.
  Future<Database?> lane() => _lane ??= () async {
    if (_laneHash == null) return null;
    final path = await _ensureCopied('lane.sqlite', _laneHash, _dir, prefs);
    return openDatabase(path, readOnly: true, singleInstance: true);
  }();

  /// The tafsir works (tafsir.dart), copied out of the APK the first time a Verse screen asks; null
  /// when this build has none.
  Future<Database?> tafsir() async {
    final db = await (_tafsir ??= () async {
      if (_tafsirHash == null) return null;
      final path = await _ensureCopied('tafsir.sqlite', _tafsirHash, _dir, prefs);
      return openDatabase(path, readOnly: true, singleInstance: true);
    }());
    if (db != null) await Edits.current.openTafsir(db); // the passages verified, and the reader's own marks
    return db;
  }

  /// The hadith commentaries (commentary.dart), copied out of the APK the first time a Hadith screen
  /// asks; null when this build has none.
  Future<Database?> commentary() => _commentary ??= () async {
    if (_commentaryHash == null) return null;
    final path = await _ensureCopied('commentary.sqlite', _commentaryHash, _dir, prefs);
    return openDatabase(path, readOnly: true, singleInstance: true);
  }();

  /// The hadith database, copied out of the APK the first time a collection is opened.
  Future<Database?> hadith() => _hadith ??= () async {
    if (_hadithHash == null) return null;
    final path = await _ensureCopied('hadith.sqlite', _hadithHash, _dir, prefs);
    return openDatabase(path, readOnly: true, singleInstance: true);
  }();

  /// The books (kitab) of a collection, in the order of the print.
  Future<List<HadithBook>> hadithBooks(String collection) async {
    final h = (await hadith())!;
    // A book's range is its first and last numbered hadith in reading order: the print's
    // Abd al-Baqi numbers have a few strays inside books (a cross-reference), so min/max
    // would mislead. Only the print's own numbers (the user, 2026-12-23).
    final scheme = hadithNumberScheme(collection);
    final range = <int, (String, String)>{};
    for (final r in await h.rawQuery(
      'SELECT x.book_no, p.value v FROM hadith x '
      'JOIN hadith_ref p ON p.hadith_key = x.key AND p.scheme = ? '
      'WHERE x.collection = ? ORDER BY x.seq',
      [scheme, collection],
    )) {
      final book = r['book_no'] as int;
      final v = (r['v'] as String).split('.').first;
      range[book] = (range[book]?.$1 ?? v, v);
    }
    final marks = await headingMarks(h, collection, 'book');
    return [
      for (final r in await h.rawQuery(
        'SELECT b.book_no, b.number, b.title_ar, b.title_en, count(x.key) n FROM hadith_book b '
        'JOIN hadith x ON x.collection = b.collection AND x.book_no = b.book_no '
        'WHERE b.collection = ? GROUP BY b.book_no ORDER BY b.book_no',
        [collection],
      ))
        HadithBook(
          r['book_no'] as int,
          r['number'] as String?,
          r['title_ar'] as String,
          r['title_en'] as String?,
          r['n'] as int,
          range[r['book_no']]?.$1,
          range[r['book_no']]?.$2,
          marks: marks[r['book_no']] ?? const [],
        ),
    ];
  }

  /// The hadith of one book, in the order of the print.
  Future<List<String>> hadithKeys(String collection, int bookNo) async {
    final h = (await hadith())!;
    return [
      for (final r in await h.rawQuery('SELECT key FROM hadith WHERE collection = ? AND book_no = ? ORDER BY seq', [
        collection,
        bookNo,
      ]))
        r['key'] as String,
    ];
  }

  Future<HadithData> hadithData(String key) async {
    final h = (await hadith())!;
    final x = (await h.rawQuery(
      'SELECT h.collection, h.seq, h.chapter_no, c.title_ar, c.intro_ar, c.margin_ar, '
      '(SELECT min(seq) FROM hadith y WHERE y.collection = h.collection AND y.chapter_no = h.chapter_no) first '
      'FROM hadith h LEFT JOIN hadith_chapter c ON c.collection = h.collection AND c.chapter_no = h.chapter_no '
      'WHERE h.key = ?',
      [key],
    )).first;
    final notes = _hadithRefNotes ??= (await h.rawQuery('PRAGMA table_info(hadith_ref)'))
        .any((c) => c['name'] == 'note');
    final withNotes = [
      for (final r in await h.rawQuery(
        'SELECT scheme, value${notes ? ', note' : ''} FROM hadith_ref WHERE hadith_key = ? ORDER BY rowid',
        [key],
      ))
        (r['scheme'] as String, r['value'] as String, notes ? r['note'] as String? : null),
    ];
    final refs = [for (final r in withNotes) (r.$1, r.$2)];
    final collection = x['collection'] as String;
    final number = hadithDisplayNumber(collection, refs);
    final placed = _hadithPlaced ??= (await h.rawQuery(
      "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hadith_translation_place'",
    )).isNotEmpty;
    final place = placed
        ? 'LEFT JOIN hadith_translation_place p ON p.translation_id = x.translation_id '
              'AND p.hadith_key = x.hadith_key AND p.seq = x.seq '
        : '';
    return HadithData(
      key: key,
      collection: collection,
      number: number,
      numberNote: hadithNumberNote(collection, withNotes),
      chapterTitle: hidePrintMarks((x['title_ar'] as String?) ?? ''),
      chapterIntro: hidePrintMarks((x['intro_ar'] as String?) ?? ''),
      chapterMargin: hidePrintMarks((x['margin_ar'] as String?) ?? ''),
      firstInChapter: x['first'] == x['seq'],
      chapterMarks: x['chapter_no'] == null
          ? const []
          : (await headingMarks(h, collection, 'chapter', number: x['chapter_no'] as int))[x['chapter_no']] ?? const [],
      words: await _wordsOf(key),
      refs: refs,
      english: [
        for (final r in await h.rawQuery(
          'SELECT t.translator, x.sunnah_number, x.text, ${placed ? 'p.same' : 'NULL'} same '
          'FROM hadith_translation_text x JOIN hadith_translation t ON t.id = x.translation_id $place'
          'WHERE x.hadith_key = ? '
          "AND t.id NOT LIKE '%.own.%' ORDER BY x.seq", // the reader's own are shown apart (edits/own.dart)
          [key],
        ))
          HadithEnglish(
            r['translator'] as String,
            r['sunnah_number'] as String,
            r['text'] as String,
            (r['same'] as num?)?.toDouble(),
            placed: placed,
          ),
      ],
    );
  }

  /// Lane's entries for a QAC root, through lane_root_link (script 07): the
  /// whole entry, or only the linked passage when the source files the root
  /// inside another entry.
  Future<List<LaneEntry>> laneEntries(String rootBw) async {
    final lane = await this.lane();
    if (lane == null) return [];
    final out = <LaneEntry>[];
    for (final e in await lane.rawQuery(
      'SELECT e.id, e.root_ar, e.source_ref, e.page, l.segment_id FROM '
      '(SELECT root_bw, entry_id, segment_id FROM lane_root_link UNION '
      'SELECT root_bw, entry_id, segment_id FROM hadith_lane_root_link) l '
      'JOIN dict_entry e ON e.id = l.entry_id WHERE l.root_bw = ? ORDER BY e.id, l.segment_id',
      [rootBw],
    )) {
      final segment = e['segment_id'] as int?;
      final segs = [
        for (final s in await lane.rawQuery(
          segment == null
              ? 'SELECT id, headword_ar, body_html FROM dict_segment WHERE entry_id = ? ORDER BY seq'
              : 'SELECT id, headword_ar, body_html FROM dict_segment WHERE id = ?',
          [segment ?? e['id']],
        ))
          (s['id'] as int, s['headword_ar'] as String?, s['body_html'] as String),
      ];
      out.add(LaneEntry(e['root_ar'] as String, e['source_ref'] as String, e['page'] as String?, segs));
    }
    return out;
  }

  /// The passages that explain a word's stems, best first (lane_word_link),
  /// each followed by the passages it refers to (lane_passage_ref, one level).
  Future<List<LanePassage>> wordPassages(String wordKey) async {
    final lane = await this.lane();
    if (lane == null) return [];
    const cols = 's.id, e.root_ar, s.page, s.body_html FROM dict_segment s JOIN dict_entry e ON e.id = s.entry_id';
    final analysis = isLookupWord(wordKey)
        ? splitLookupKey(wordKey).$1
        : isHadithWord(wordKey)
        ? (await _hadithToken(wordKey))?.analysis
        : null;
    final main = !isHadithWord(wordKey) && !isLookupWord(wordKey)
        ? await lane.rawQuery(
            'SELECT w.rule, w.sense, $cols JOIN lane_word_link w ON w.segment_id = s.id '
            'WHERE w.word_id = ? ORDER BY w.segment_no, w.rank',
            [await wordId(wordKey)],
          )
        : analysis == null
        ? const <Map<String, Object?>>[]
        : await lane.rawQuery(
            'SELECT w.rule, $cols JOIN hadith_analysis_link w ON w.segment_id = s.id '
            'WHERE w.analysis_id = ? ORDER BY w.segment_no, w.rank',
            [analysis],
          );
    final seen = {for (final r in main) r['id'] as int};
    final out = <LanePassage>[];
    LanePassage of(Map<String, Object?> r, String rule, {String? kind, String label = ''}) => LanePassage(
      r['id'] as int,
      r['root_ar'] as String,
      r['page'] as String?,
      r['body_html'] as String,
      rule,
      refKind: kind,
      refLabel: label,
      sense: kind == null ? r['sense'] as String? : null,
    );
    for (final m in main) {
      out.add(of(m, m['rule'] as String));
      for (final r in await lane.rawQuery(
        'SELECT x.kind, x.label, $cols JOIN lane_passage_ref x ON x.ref_segment_id = s.id '
        'WHERE x.segment_id = ? ORDER BY x.ord',
        [m['id']],
      )) {
        if (seen.add(r['id'] as int)) out.add(of(r, '', kind: r['kind'] as String, label: r['label'] as String));
      }
    }
    return out;
  }
}
