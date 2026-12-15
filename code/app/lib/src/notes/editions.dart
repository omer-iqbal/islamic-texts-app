import 'package:sqflite/sqflite.dart';

/// The translations the app offers and the notes under them (tables edition,
/// translation_text and commentary; code/docs/translation-editions.md).

/// One translation. [translator] is the name shown over its text: the
/// author, with the edition's name when one author has several.
class TranslationInfo {
  const TranslationInfo(this.id, this.translator, this.language, this.rtl, {this.hasNotes = false});
  final String id, translator, language;
  final bool rtl, hasNotes;
}

/// Every translation a reader can choose, English first. A second copy of
/// the same text (edition.duplicate_of) is left out.
Future<List<TranslationInfo>> loadTranslations(DatabaseExecutor db) async {
  final rows = await db.rawQuery(
    'SELECT e.edition_id, n.name, n.author, e.language, e.direction, '
    'EXISTS (SELECT 1 FROM commentary c WHERE c.edition_id = coalesce(e.notes_edition_id, e.edition_id)) notes '
    "FROM edition e JOIN edition_name n ON n.edition_id = e.edition_id AND n.language = 'en' "
    "WHERE e.kind = 'translation' AND e.duplicate_of IS NULL ORDER BY e.language = 'en' DESC, e.edition_id",
  );
  final editionsOf = <String, int>{};
  for (final r in rows) {
    editionsOf.update('${r['language']} ${r['author']}', (n) => n + 1, ifAbsent: () => 1);
  }
  return [
    for (final r in rows)
      TranslationInfo(
        r['edition_id'] as String,
        editionsOf['${r['language']} ${r['author']}']! > 1 ? '${r['author']} · ${r['name']}' : r['author'] as String,
        r['language'] as String,
        r['direction'] == 'rtl',
        hasNotes: r['notes'] == 1,
      ),
  ];
}

/// A translator's note: [text] is its paragraphs, separated by newlines.
class Note {
  const Note(this.number, this.edition, this.author, this.surah, this.ayah, this.text);
  final String number, edition, author, text;
  final int surah, ayah; // the ayah the note is on
}

/// The note that marker [number] points to in translation [editionId]'s text
/// of [surah]:[ayah]; null when the source has the marker but not the note.
/// The notes may be another edition's (edition.notes_edition_id). Numbers may
/// start again in each surah and a few are used twice in one, so the ayah's
/// own note is taken before another of the surah.
Future<Note?> loadNote(DatabaseExecutor db, String editionId, int surah, int ayah, String number) async {
  final rows = await db.rawQuery(
    'SELECT c.note_no, c.text, n.name, n.author, w.surah_no, w.ayah_no FROM commentary c '
    'JOIN word w ON w.word_id = c.first_word_id '
    "JOIN edition_name n ON n.edition_id = c.edition_id AND n.language = 'en' "
    'WHERE c.edition_id = (SELECT coalesce(notes_edition_id, edition_id) FROM edition WHERE edition_id = ?) '
    "AND c.kind = 'note' AND c.note_no = ? "
    'AND c.first_word_id BETWEEN (SELECT min(word_id) FROM word WHERE surah_no = ?) '
    'AND (SELECT max(word_id) FROM word WHERE surah_no = ?) '
    'ORDER BY w.ayah_no = ? DESC, c.seq LIMIT 1',
    [editionId, number, surah, surah, ayah],
  );
  if (rows.isEmpty) return null;
  final r = rows.single;
  return Note(
    r['note_no'] as String,
    r['name'] as String,
    r['author'] as String,
    r['surah_no'] as int,
    r['ayah_no'] as int,
    r['text'] as String,
  );
}
