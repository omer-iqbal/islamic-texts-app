import 'package:sqflite/sqflite.dart';

/// The page of each translation's print on which an ayah starts, by (edition, surah, ayah): the table
/// quran_translation_page (translation_pages.py), for the ayahs that [where] picks. Few editions have pages.
Future<Map<(String, int, int), int>> printPages(DatabaseExecutor db, String where, List<Object?> args) async {
  if ((await db.rawQuery("SELECT 1 FROM sqlite_master WHERE name = 'quran_translation_page'")).isEmpty) return const {};
  return {
    for (final r in await db.rawQuery(
      'SELECT edition_id, surah_no, ayah_no, page FROM quran_translation_page WHERE $where',
      args,
    ))
      (r['edition_id'] as String, r['surah_no'] as int, r['ayah_no'] as int): r['page'] as int,
  };
}
