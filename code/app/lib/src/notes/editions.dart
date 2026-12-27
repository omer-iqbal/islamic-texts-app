import 'package:sqflite/sqflite.dart';

/// The translations the app offers and the notes under them (tables edition,
/// quran_translation_text and quran_commentary; code/docs/translation-editions.md).

/// One translation. [translator] is the name shown over its text: the
/// author, with the edition's name when one author has several.
class TranslationInfo {
  const TranslationInfo(this.id, this.translator, this.language, this.rtl, {this.hasNotes = false});
  final String id, translator, language;
  final bool rtl, hasNotes;
}

/// Translations the app once offered and now hides, each with the printed edition of the same text
/// that took its place (the user, 2026-12-24 and 2026-12-26). Settings and study plans saved before then name them.
const keptEditions = {
  'en.pickthall': 'en.pickthall-meaning-1930',
  'en.wahiduddin': 'en.wahiduddin-khan-goodword-2016',
  'en.yusufali': 'en.yusuf-ali-commentary-1938',
};

/// A saved choice of translations, in its order, with the kept edition for a hidden one, each once.
List<String> keptTranslations(Iterable<String> ids) => {for (final id in ids) keptEditions[id] ?? id}.toList();

/// Every translation a reader can choose, English first. A second copy of
/// the same text (edition.duplicate_of) is left out.
Future<List<TranslationInfo>> loadTranslations(DatabaseExecutor db) async {
  final rows = await db.rawQuery(
    'SELECT e.edition_id, n.name, n.author, e.language, e.direction, '
    'EXISTS (SELECT 1 FROM quran_commentary c WHERE c.edition_id = coalesce(e.notes_edition_id, e.edition_id)) notes '
    "FROM edition e JOIN edition_name n ON n.edition_id = e.edition_id AND n.language = 'en' "
    "WHERE e.kind = 'translation' AND e.duplicate_of IS NULL AND e.edition_id NOT LIKE '%.own' ORDER BY e.language = 'en' DESC, e.edition_id",
  );
  final verified = await fullyVerified(db);
  final editionsOf = <String, int>{};
  for (final r in rows) {
    editionsOf.update('${r['language']} ${r['author']}', (n) => n + 1, ifAbsent: () => 1);
  }
  return [
    for (final r in rows)
      TranslationInfo(
        r['edition_id'] as String,
        (editionsOf['${r['language']} ${r['author']}']! > 1 ? '${r['author']} · ${r['name']}' : r['author'] as String) +
            (verified.contains(r['edition_id']) ? ' (verified)' : ''),
        r['language'] as String,
        r['direction'] == 'rtl',
        hasNotes: r['notes'] == 1,
      ),
  ];
}

/// The translations whose every ayah is verified (table verification, written by 14_text.py).
Future<Set<String>> fullyVerified(DatabaseExecutor db) async {
  if ((await db.rawQuery("SELECT 1 FROM sqlite_master WHERE name = 'verification'")).isEmpty) return {};
  return {
    for (final r in await db.rawQuery(
      'SELECT v.edition_id FROM (SELECT DISTINCT edition_id, surah_no, ayah_no FROM verification '
      "WHERE note_no = '') v GROUP BY v.edition_id "
      'HAVING count(*) = (SELECT count(*) FROM quran_translation_text t WHERE t.edition_id = v.edition_id)',
    ))
      r['edition_id'] as String,
  };
}

/// A note's marker inside a translation's text: [^45], [^25a], [^2122-A].
final noteMarker = RegExp(r'\[\^(\d+(?:-?[A-Za-z])?)\]');

/// The notes that the markers of [text] open, each once, in the text's order: what a reader sees of the
/// notes of [surah]:[ayah] in translation [editionId]. (14_text.py's verse_notes finds the same.)
Future<List<Note>> verseNotes(DatabaseExecutor db, String editionId, int surah, int ayah, String text) async {
  final out = <String, Note>{};
  for (final number in {for (final m in noteMarker.allMatches(text)) m[1]!}) {
    final n = await loadNote(db, editionId, surah, ayah, number);
    if (n != null) out.putIfAbsent('${n.ayah} ${n.number}', () => n);
  }
  return out.values.toList();
}

/// The verses, in every translation that uses the notes of [notesEdition], with a marker that opens its
/// note [number] of [surah]:[ayah]: (translation, ayah).
Future<List<(String, int)>> versesOfNote(
  DatabaseExecutor db,
  String notesEdition,
  int surah,
  int ayah,
  String number,
) async {
  final out = <(String, int)>[];
  for (final r in await db.rawQuery(
    'SELECT t.edition_id, t.ayah_no FROM edition e JOIN quran_translation_text t ON t.edition_id = e.edition_id '
    'WHERE coalesce(e.notes_edition_id, e.edition_id) = ? AND t.surah_no = ? AND t.text LIKE ?',
    [notesEdition, surah, '%[^$number]%'],
  )) {
    final edition = r['edition_id'] as String, at = r['ayah_no'] as int;
    final n = await loadNote(db, edition, surah, at, number);
    if (n == null || n.ayah == ayah) out.add((edition, at)); // no note yet: a new one ends the verse's mark
  }
  return out;
}

/// A translator's note: [text] is its paragraphs, separated by newlines.
class Note {
  const Note(this.number, this.edition, this.author, this.surah, this.ayah, this.text, {this.editionId = ''});
  final String number, edition, author, text;

  /// The edition that owns the note (notes_edition_id resolved): where an edit of it goes.
  final String editionId;
  final int surah, ayah; // the ayah the note is on
}

/// The note that marker [number] of [surah]:[ayah] in translation [editionId] opens when there is none yet: no text,
/// in the edition that has the notes. The reader can write it (Edits.openedNote).
Future<Note?> emptyNote(DatabaseExecutor db, String editionId, int surah, int ayah, String number) async {
  final rows = await db.rawQuery(
    'SELECT n.edition_id, n.name, n.author FROM edition e '
    'JOIN edition_name n ON n.edition_id = coalesce(e.notes_edition_id, e.edition_id) '
    "WHERE e.edition_id = ? AND n.language = 'en'",
    [editionId],
  );
  if (rows.isEmpty) return null;
  final r = rows.first;
  return Note(
    number,
    r['name'] as String,
    r['author'] as String,
    surah,
    ayah,
    '',
    editionId: r['edition_id'] as String,
  );
}

/// The note that marker [number] points to in translation [editionId]'s text
/// of [surah]:[ayah]; null when the source has the marker but not the note.
/// The notes may be another edition's (edition.notes_edition_id). Numbers may
/// start again in each surah and a few are used twice in one, so the ayah's
/// own note is taken before another of the surah.
Future<Note?> loadNote(DatabaseExecutor db, String editionId, int surah, int ayah, String number) async {
  final rows = await db.rawQuery(
    'SELECT c.edition_id, c.note_no, c.text, n.name, n.author, w.surah_no, w.ayah_no FROM quran_commentary c '
    'JOIN word w ON w.word_id = c.first_word_id '
    "JOIN edition_name n ON n.edition_id = c.edition_id AND n.language = 'en' "
    'WHERE c.edition_id = (SELECT coalesce(notes_edition_id, edition_id) FROM edition WHERE edition_id = ?) '
    'AND c.note_no = ? '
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
    editionId: r['edition_id'] as String,
  );
}
