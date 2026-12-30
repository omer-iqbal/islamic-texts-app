import 'package:sqflite/sqflite.dart';

/// The page of the print that note [number] of [surah]:[ayah] in [editionId] starts on (table quran_note_page); '' when
/// it has none but others of the edition do: one that the reader added. Null: the edition's notes have no pages.
Future<String?> notePage(DatabaseExecutor db, String editionId, int surah, int ayah, String number) async {
  if ((await db.rawQuery("SELECT 1 FROM sqlite_master WHERE name = 'quran_note_page'")).isEmpty) return null;
  final rows = await db.rawQuery(
    'SELECT page FROM quran_note_page WHERE edition_id = ? AND surah_no = ? AND ayah_no = ? AND note_no = ?',
    [editionId, surah, ayah, number],
  );
  if (rows.isNotEmpty) return '${rows.single['page']}';
  final any = await db.rawQuery('SELECT 1 FROM quran_note_page WHERE edition_id = ? LIMIT 1', [editionId]);
  return any.isEmpty ? null : '';
}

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
