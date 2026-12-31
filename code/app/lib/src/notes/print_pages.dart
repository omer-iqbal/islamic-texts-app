import 'package:sqflite/sqflite.dart';

import 'page_span.dart';

/// The pages of the print that note [number] of [surah]:[ayah] in [editionId] stands on (table quran_note_page); '' when
/// it has none but others of the edition do: one that the reader added. Null: the edition's notes have no pages.
Future<String?> notePage(DatabaseExecutor db, String editionId, int surah, int ayah, String number) async {
  if ((await db.rawQuery("SELECT 1 FROM sqlite_master WHERE name = 'quran_note_page'")).isEmpty) return null;
  final rows = await db.rawQuery(
    'SELECT page, last_page FROM quran_note_page WHERE edition_id = ? AND surah_no = ? AND ayah_no = ? AND note_no = ?',
    [editionId, surah, ayah, number],
  );
  if (rows.isNotEmpty) return _pages(rows.single);
  final any = await db.rawQuery('SELECT 1 FROM quran_note_page WHERE edition_id = ? LIMIT 1', [editionId]);
  return any.isEmpty ? null : '';
}

String _pages(Map<String, Object?> r) => '${PageSpan(r['page'] as int, r['last_page'] as int)}';

/// The pages of each translation's print on which an ayah stands (PageSpan), by (edition, surah, ayah): the table
/// quran_translation_page (translation_pages.py), for the ayahs that [where] picks. Few editions have pages.
Future<Map<(String, int, int), String>> printPages(DatabaseExecutor db, String where, List<Object?> args) async {
  if ((await db.rawQuery("SELECT 1 FROM sqlite_master WHERE name = 'quran_translation_page'")).isEmpty) return const {};
  return {
    for (final r in await db.rawQuery(
      'SELECT edition_id, surah_no, ayah_no, page, last_page FROM quran_translation_page WHERE $where',
      args,
    ))
      (r['edition_id'] as String, r['surah_no'] as int, r['ayah_no'] as int): _pages(r),
  };
}
