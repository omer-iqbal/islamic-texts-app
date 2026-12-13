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
  /// MushafEdition): pages and lines from its own word table, and, for
  /// IndoPak, its own paras (seven start at a different ayah).
  static Future<QuranLayout> load(Database content, {String mushaf = 'madinah'}) async {
    final indopak = mushaf == 'indopak';
    final words = {
      for (final r in await content.rawQuery(
        indopak
            ? "SELECT w.surah || ':' || w.ayah k, min(i.page) s, max((i.page - 1) * 15 + i.line) e "
                  'FROM word w JOIN indopak_word i ON i.qul_id = w.qul_id GROUP BY w.surah, w.ayah'
            : "SELECT surah || ':' || ayah k, min(page) s, max((page - 1) * 15 + line) e FROM word GROUP BY surah, ayah",
      ))
        r['k'] as String: (r['s'] as int, r['e'] as int),
    };
    final paras = indopak
        ? {
            for (final r in await content.rawQuery('SELECT juz, surah, ayah FROM indopak_juz'))
              '${r['surah']}:${r['ayah']}': r['juz'] as int,
          }
        : const <String, int>{};
    var para = 1;
    final ayahs = [
      for (final r in await content.rawQuery('SELECT surah, ayah, ruku, juz FROM ayah ORDER BY surah, ayah'))
        QuranAyah(
          r['surah'] as int,
          r['ayah'] as int,
          words['${r['surah']}:${r['ayah']}']!.$2,
          r['ruku'] as int,
          juz: indopak ? (para = paras['${r['surah']}:${r['ayah']}'] ?? para) : r['juz'] as int,
        ),
    ];
    return QuranLayout(ayahs, startPages: [for (final a in ayahs) words[a.key]!.$1]);
  }
}
