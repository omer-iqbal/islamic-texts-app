import 'package:sqflite/sqflite.dart';

import 'quran_sections.dart';

/// The Quran's ayahs with where each ends on the mushaf and its ruku, read
/// once from content.sqlite. Plans store ayah keys ('2:255'); the layout
/// turns them into indices for [cutSections] and back.
class QuranLayout {
  /// [startPages]: the page each ayah's first word is on; without it (tests), the page after the
  /// previous ayah's last line.
  QuranLayout(this.ayahs, {this.startPages}) : _index = {for (var i = 0; i < ayahs.length; i++) ayahs[i].key: i};

  final List<QuranAyah> ayahs;
  final List<int>? startPages;
  final Map<String, int> _index;
  late final List<int> lines = ayahLines(ayahs);
  late final int totalLines = lines.fold(0, (a, b) => a + b);

  int get length => ayahs.length;

  /// Index of ayah [key] ('2:255'); throws for an unknown key.
  int indexOf(String key) {
    final i = _index[key];
    if (i == null) throw ArgumentError.value(key, 'key', 'not an ayah');
    return i;
  }

  String keyAt(int i) => ayahs[i].key;

  /// Page of the line an ayah ends on.
  int endPage(int i) => (ayahs[i].endLine - 1) ~/ 15 + 1;

  /// Page an ayah's first word is on.
  int startPage(int i) => startPages?[i] ?? (i == 0 ? 1 : ayahs[i - 1].endLine ~/ 15 + 1);

  /// Indices of the first and last ayah of surah [surah].
  (int, int) surahRange(int surah) {
    final a = _index['$surah:1']!;
    var b = a;
    while (b + 1 < ayahs.length && ayahs[b + 1].surah == surah) {
      b++;
    }
    return (a, b);
  }

  /// The layout of mushaf [mushaf] ('madinah' or 'indopak', see
  /// MushafEdition): pages and lines from its rows of mushaf_word, each
  /// ayah's ruku (division ruku) and its juz in that mushaf (the mushaf's
  /// juz division: seven IndoPak paras start at a different ayah).
  static Future<QuranLayout> load(Database content, {String mushaf = 'madinah'}) async {
    final words = {
      for (final r in await content.rawQuery(
        "SELECT w.surah_no || ':' || w.ayah_no k, min(m.page) s, max((m.page - 1) * 15 + m.line) e "
        'FROM mushaf_word m JOIN word w USING (word_id) WHERE m.mushaf_id = ? GROUP BY w.surah_no, w.ayah_no',
        [mushaf],
      ))
        r['k'] as String: (r['s'] as int, r['e'] as int),
    };
    // The ayahs each ruku and juz starts at; an ayah is in the last one that started at or before it.
    final starts = <String, Map<String, int>>{'ruku': {}, 'juz': {}};
    for (final r in await content.rawQuery(
      'SELECT d.name, u.seq, u.first_surah_no, u.first_ayah_no FROM division d JOIN division_unit u USING (division_id) '
      "WHERE (d.name = 'ruku' AND d.mushaf_id IS NULL) OR (d.name = 'juz' AND d.mushaf_id = ?)",
      [mushaf],
    )) {
      starts[r['name']]!['${r['first_surah_no']}:${r['first_ayah_no']}'] = r['seq'] as int;
    }
    var ruku = 1, juz = 1;
    final ayahs = [
      for (final r in await content.rawQuery('SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no, ayah_no'))
        if ('${r['surah_no']}:${r['ayah_no']}' case final k)
          QuranAyah(
            r['surah_no'] as int,
            r['ayah_no'] as int,
            words[k]!.$2,
            ruku = starts['ruku']![k] ?? ruku,
            juz: juz = starts['juz']![k] ?? juz,
          ),
    ];
    return QuranLayout(ayahs, startPages: [for (final a in ayahs) words[a.key]!.$1]);
  }
}
