import 'package:sqflite/sqflite.dart';

/// Which verses of one surah a translation's print sets together as one flowing text: the table
/// quran_translation_group (translation_groups.py). Every ayah is in one group.
class SurahGroups {
  const SurahGroups(this.surah, this.ayahs, this.starts);

  /// [ayahs]: how many the surah has.
  final int surah, ayahs;

  /// The first ayah of each group.
  final Set<int> starts;

  /// The first and the last ayah of [ayah]'s group.
  (int, int) of(int ayah) {
    var first = ayah, last = ayah;
    while (first > 1 && !starts.contains(first)) {
      first--;
    }
    while (last < ayahs && !starts.contains(last + 1)) {
      last++;
    }
    return (first, last);
  }

  /// With [first]..[last] as one group: the groups it cuts into end before it or start after it.
  SurahGroups withGroup(int first, int last) => SurahGroups(surah, ayahs, {
    for (final a in starts)
      if (a <= first || a > last) a,
    first,
    if (last < ayahs) last + 1,
  });
}

/// The groups of surah [surah] in every translation that has them, by edition.
Future<Map<String, SurahGroups>> verseGroups(DatabaseExecutor db, int surah) async {
  if ((await db.rawQuery("SELECT 1 FROM sqlite_master WHERE name = 'quran_translation_group'")).isEmpty) {
    return const {};
  }
  final starts = <String, Set<int>>{}, last = <String, int>{};
  for (final r in await db.rawQuery(
    'SELECT edition_id, first_ayah, last_ayah FROM quran_translation_group WHERE surah_no = ? ORDER BY first_ayah',
    [surah],
  )) {
    final id = r['edition_id'] as String;
    (starts[id] ??= {}).add(r['first_ayah'] as int);
    last[id] = r['last_ayah'] as int;
  }
  return {for (final id in starts.keys) id: SurahGroups(surah, last[id]!, starts[id]!)};
}
