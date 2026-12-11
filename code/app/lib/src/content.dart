import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite/sqflite.dart';

import 'perf.dart';

class Surah {
  const Surah(this.id, this.ayahCount, this.meccan, this.startPage, this.nameAr, this.nameLatin, this.nameEn);
  final int id, ayahCount, startPage;
  final bool meccan;
  final String nameAr, nameLatin, nameEn;
}

class PageWord {
  const PageWord(this.key, this.glyph, this.surah, this.ayah, this.isEnd);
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
  PageData(this.page, this.lines, this.juz, this.surah);
  final int page;
  final List<PageLine> lines;
  final int juz, surah;
}

class VerseWord {
  const VerseWord(this.key, this.text, this.isEnd);
  final String key, text;
  final bool isEnd;
}

class VerseTranslation {
  const VerseTranslation(this.id, this.translator, this.language, this.rtl, this.text);
  final String id, translator, language, text;
  final bool rtl;
}

class VerseData {
  const VerseData(this.surah, this.ayah, this.page, this.words, this.translations);
  final int surah, ayah, page;
  final List<VerseWord> words;
  final List<VerseTranslation> translations;
}

class Segment {
  const Segment(this.type, this.formAr, this.pos, this.posLabel, this.features, this.lemmaAr, this.rootAr);
  final String type, formAr, pos, posLabel;
  final List<String> features;
  final String? lemmaAr, rootAr;
}

class WordData {
  const WordData(this.key, this.text, this.segments, this.roots);
  final String key, text;
  final List<Segment> segments;
  final List<(String bw, String ar, String source, bool primary)> roots;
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
  const LanePassage(this.id, this.rootAr, this.page, this.html, this.rule, {this.refKind, this.refLabel = ''});
  final int id;
  final String rootAr;
  final String? page;
  final String html;
  final String rule; // verb_form, verb_headword, headword, listed_in_text, participle_verb_form, headword_letters, in_passage_text, override (reviewed by hand); '' for a copy
  final String? refKind; // next, previous, form, word, form_art, word_art: set when copied by a reference
  final String refLabel; // the form number or the Arabic word Lane wrote

  bool get lettersOnly => rule == 'headword_letters';
  bool get mentionOnly => rule == 'in_passage_text';
  bool get listedIn => rule == 'listed_in_text';
  bool get isCopy => refKind != null;
}

/// The read-only content databases, copied out of the APK on first launch
/// (sqlite cannot read inside the APK). Lane is a separate file, copied in
/// the background after the surah list is on screen.
class Content {
  Content._(this.db, this.prefs, this._dir, this._laneHash);

  final Database db;
  final SharedPreferences prefs;
  final String _dir;
  final String? _laneHash;
  Future<Database?>? _lane;
  late final List<Surah> surahs;
  late final List<String> _basmala;
  final Map<int, PageData> _pages = {};

  static Future<Content> open() async {
    final sw = Stopwatch()..start();
    final prefs = await SharedPreferences.getInstance();
    final manifest = jsonDecode(await rootBundle.loadString('assets/bundle.json')) as Map<String, dynamic>;
    final outputs = (manifest['outputs'] as Map).cast<String, String>();
    final dir = await getDatabasesPath();
    final path = await _ensureCopied('content.sqlite', outputs['content.sqlite'], dir, prefs);
    final db = await openDatabase(path, readOnly: true, singleInstance: true);
    final c = Content._(db, prefs, dir, outputs['lane.sqlite']);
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
    for (final r in await db.rawQuery('SELECT surah, name, language FROM surah_name WHERE is_primary = 1')) {
      names.putIfAbsent(r['surah'] as int, () => {})[r['language'] as String] = r['name'] as String;
    }
    surahs = [
      for (final r in await db.rawQuery('SELECT id, ayah_count, revelation_type, start_page FROM surah ORDER BY id'))
        Surah(
          r['id'] as int,
          r['ayah_count'] as int,
          r['revelation_type'] == 'meccan',
          r['start_page'] as int,
          names[r['id']]?['ar'] ?? '',
          names[r['id']]?['ar-Latn'] ?? '',
          names[r['id']]?['en'] ?? '',
        ),
    ];
    _basmala = [
      for (final r in await db.rawQuery(
        "SELECT glyph_v1 FROM word WHERE surah = 1 AND ayah = 1 AND kind = 'word' ORDER BY position",
      ))
        r['glyph_v1'] as String,
    ];
  }

  /// Glyphs of the basmala, drawn with page 1's font.
  List<String> get basmalaGlyphs => _basmala;

  int? get lastPage => prefs.getInt('last_page');
  void saveLastPage(int page) => prefs.setInt('last_page', page);

  PageData? cachedPage(int page) => _pages[page];

  Future<PageData> page(int page) async {
    final hit = _pages[page];
    if (hit != null) return hit;
    final lines = [
      for (final r in await db.rawQuery(
        'SELECT line, line_type, is_centered, surah FROM mushaf_line WHERE page = ? ORDER BY line',
        [page],
      ))
        PageLine(r['line'] as int, r['line_type'] as String, r['is_centered'] == 1, r['surah'] as int?),
    ];
    final byLine = {for (final l in lines) l.line: l};
    for (final r in await db.rawQuery(
      'SELECT key, glyph_v1, surah, ayah, kind, line FROM word WHERE page = ? ORDER BY line, qul_id',
      [page],
    )) {
      byLine[r['line'] as int]!.words.add(
        PageWord(
          r['key'] as String,
          r['glyph_v1'] as String,
          r['surah'] as int,
          r['ayah'] as int,
          r['kind'] == 'ayah_end',
        ),
      );
    }
    final first = await db.rawQuery('SELECT juz, surah FROM ayah WHERE page = ? ORDER BY surah, ayah LIMIT 1', [page]);
    final data = PageData(page, lines, first.first['juz'] as int, first.first['surah'] as int);
    if (_pages.length > 40) _pages.remove(_pages.keys.first);
    return _pages[page] = data;
  }

  Future<int> pageOfAyah(int surah, int ayah) async {
    final r = await db.rawQuery('SELECT page FROM ayah WHERE surah = ? AND ayah = ?', [surah, ayah]);
    return r.isEmpty ? 0 : r.first['page'] as int;
  }

  Future<VerseData> verse(int surah, int ayah) async {
    final words = [
      for (final r in await db.rawQuery(
        'SELECT key, text, kind FROM word WHERE surah = ? AND ayah = ? ORDER BY position',
        [surah, ayah],
      ))
        VerseWord(r['key'] as String, r['text'] as String, r['kind'] == 'ayah_end'),
    ];
    final translations = [
      for (final r in await db.rawQuery(
        'SELECT t.id, t.translator, t.language, t.direction, x.text FROM translation_text x '
        'JOIN translation t ON t.id = x.translation_id WHERE x.surah = ? AND x.ayah = ? '
        "ORDER BY t.language = 'en' DESC, t.id",
        [surah, ayah],
      ))
        VerseTranslation(
          r['id'] as String,
          r['translator'] as String,
          r['language'] as String,
          r['direction'] == 'rtl',
          r['text'] as String,
        ),
    ];
    return VerseData(surah, ayah, await pageOfAyah(surah, ayah), words, translations);
  }

  Future<WordData> word(String key) async {
    final w = (await db.rawQuery('SELECT text FROM word WHERE key = ?', [key])).first;
    final labels = {
      for (final r in await db.rawQuery('SELECT kind, code, label FROM qac_label'))
        '${r['kind']}:${r['code']}': r['label'] as String,
    };
    final segments = <Segment>[];
    for (final r in await db.rawQuery(
      'SELECT m.segment_type, m.pos, m.form_ar, m.features, l.lemma_ar, t.root_ar FROM morph m '
      'LEFT JOIN lemma l ON l.lemma_bw = m.lemma_bw LEFT JOIN root t ON t.root_bw = m.root_bw '
      'WHERE m.word_key = ? ORDER BY m.segment_no',
      [key],
    )) {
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
          .map((f) => labels['feature:$f'] ?? f)
          .toList();
      segments.add(
        Segment(
          r['segment_type'] as String,
          r['form_ar'] as String,
          pos,
          labels['pos:$pos'] ?? pos,
          feats,
          r['lemma_ar'] as String?,
          r['root_ar'] as String?,
        ),
      );
    }
    final roots = [
      for (final r in await db.rawQuery(
        'SELECT w.root, t.root_ar, w.source, w.is_primary FROM word_root w LEFT JOIN root t ON t.root_bw = w.root '
        'WHERE w.word_key = ? ORDER BY w.is_primary DESC',
        [key],
      ))
        (r['root'] as String, (r['root_ar'] as String?) ?? '', r['source'] as String, r['is_primary'] == 1),
    ];
    return WordData(key, w['text'] as String, segments, roots);
  }

  /// Copies Lane out of the APK once (in the background) and opens it.
  Future<Database?> lane() => _lane ??= () async {
    if (_laneHash == null) return null;
    final path = await _ensureCopied('lane.sqlite', _laneHash, _dir, prefs);
    return openDatabase(path, readOnly: true, singleInstance: true);
  }();

  /// Lane entries filed under [rootBw] (exact root match; script 07 will link
  /// words to the exact passage later).
  /// Lane's entries for a QAC root, through lane_root_link (script 07): the
  /// whole entry, or only the linked passage when the source files the root
  /// inside another entry.
  Future<List<LaneEntry>> laneEntries(String rootBw) async {
    final lane = await this.lane();
    if (lane == null) return [];
    final out = <LaneEntry>[];
    for (final e in await lane.rawQuery(
      'SELECT e.id, e.root_ar, e.source_ref, e.page, l.segment_id FROM lane_root_link l '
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
    final main = await lane.rawQuery(
      'SELECT w.rule, $cols JOIN lane_word_link w ON w.segment_id = s.id '
      'WHERE w.word_key = ? ORDER BY w.segment_no, w.rank',
      [wordKey],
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
