/// The editor's notes a hadith cites (hadith_editor_note, written by hadith_shamela_db.py; issue 100):
/// Musnad Ahmad's footnotes by the al-Risala editors (al-Arna'ut and others), kept whole, and Sunan al-Darimi's
/// grading line by its editor Husayn Asad, which is all Shamela's copy gives of his notes
/// (code/docs/hadith-sources.md, "Musnad Ahmad and Sunan al-Darimi").
///
/// Also the footnotes Musnad Ahmad's book and chapter headings cite (hadith_heading_note; issue 127): printed
/// as a raised mark after the heading with the note at the page's foot. The lists of books and chapters leave
/// the marks out (listTitle); the hadith page draws them raised and shows the notes with the first hadith under
/// the heading (the user, 2026-12-29).
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'commentary.dart' show volPage;
import 'hadith.dart' show hafsSpan;
import 'hadith_note.dart';
import 'hadith_shown.dart' show headingPieces;
import 'settings.dart';
import 'shamela_text.dart';

/// One note: the page it is printed on ('V:P') and its mark ('1', '*'), or neither (a grading line).
class EditorNote {
  const EditorNote(this.page, this.mark, this.text);
  final String? page;
  final String mark, text;
}

Future<bool> _has(DatabaseExecutor h, String table) async =>
    (await h.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [table])).isNotEmpty;

/// The notes [hadithKey] cites, in the order it cites them; none where the build has no such table.
Future<List<EditorNote>> editorNotesOf(Database h, String hadithKey) async {
  if (!await _has(h, 'hadith_editor_note')) return const [];
  return [
    for (final r in await h.rawQuery(
      'SELECT page, mark, text FROM hadith_editor_note WHERE hadith_key = ? ORDER BY seq',
      [hadithKey],
    ))
      EditorNote(r['page'] as String?, r['mark'] as String, r['text'] as String),
  ];
}

/// A footnote a book's or chapter's heading cites ([kind] 'book' or 'chapter'), with the heading.
class HeadingNote {
  const HeadingNote(this.kind, this.heading, this.note);
  final String kind, heading;
  final EditorNote note;
}

/// The notes of the headings [hadithKey] is the first hadith under: its book's, then its chapter's.
Future<List<HeadingNote>> headingNotesOf(Database h, String hadithKey) async {
  if (!await _has(h, 'hadith_heading_note')) return const [];
  final x = await h.rawQuery(
    'SELECT x.collection, x.book_no, x.chapter_no, x.seq, '
    '(SELECT min(seq) FROM hadith y WHERE y.collection = x.collection AND y.book_no = x.book_no) first_b, '
    '(SELECT min(seq) FROM hadith y WHERE y.collection = x.collection AND y.chapter_no = x.chapter_no) first_c '
    'FROM hadith x WHERE x.key = ?',
    [hadithKey],
  );
  if (x.isEmpty) return const [];
  final r = x.first;
  final out = <HeadingNote>[];
  for (final (kind, no, first, table, col) in [
    ('book', r['book_no'], r['first_b'], 'hadith_book', 'book_no'),
    ('chapter', r['chapter_no'], r['first_c'], 'hadith_chapter', 'chapter_no'),
  ]) {
    if (no == null || first != r['seq']) continue;
    for (final n in await h.rawQuery(
      'SELECT n.page, n.mark, n.text, t.title_ar FROM hadith_heading_note n '
      'LEFT JOIN $table t ON t.collection = n.collection AND t.$col = n.number '
      'WHERE n.collection = ? AND n.kind = ? AND n.number = ? ORDER BY n.seq',
      [r['collection'], kind, no],
    )) {
      out.add(
        HeadingNote(
          kind,
          (n['title_ar'] as String?) ?? '',
          EditorNote(n['page'] as String?, n['mark'] as String, n['text'] as String),
        ),
      );
    }
  }
  return out;
}

/// A heading as the hadith page draws it: its words in Hafs, and each footnote mark of [marks] it cites as a
/// small raised mark in the system font (Hafs draws Arabic-Indic digits as ayah-end ornaments).
TextSpan headingSpan(String title, Iterable<String> marks, TextStyle style) {
  if (marks.isEmpty) return hafsSpan(title, style);
  return TextSpan(
    style: style,
    children: [
      for (final (t, mark) in headingPieces(title, marks))
        mark
            ? WidgetSpan(
                alignment: PlaceholderAlignment.top,
                child: Text(
                  t.trim(),
                  key: ValueKey('heading_mark_${t.trim()}'),
                  textDirection: TextDirection.rtl,
                  style: style.copyWith(fontSize: (style.fontSize ?? 20) * 0.55, height: 1.0),
                ),
              )
            : hafsSpan(t, style),
    ],
  );
}

/// A note as shown: a footnote that runs on to the next page ends "=" on one page and goes on after "=" on
/// the next; the two pieces are shown as one, without the signs. The stored note stays as the copy has it.
String editorNoteShown(String text) => text.replaceAll(RegExp(r'\s*=[ \t]*\n[ \t]*=\s*'), ' ');

/// The heading of [collection]'s notes. That al-Darimi's copy gives only the grading is said in the note on the
/// digital text (hadithTextNote).
String editorNotesHeading(String collection) => switch (collection) {
  'sunan-darimi' => "The editor's grading (Husayn Asad)",
  _ => "The editors' notes (al-Risala print)",
};

/// The section on the hadith page: nothing where the hadith cites no note.
class EditorNotesSection extends StatefulWidget {
  const EditorNotesSection({
    super.key,
    required this.db,
    required this.hadithKey,
    required this.collection,
    this.vowels = true,
  });
  final Future<Database?> db;
  final String hadithKey, collection;
  final bool vowels;

  @override
  State<EditorNotesSection> createState() => _EditorNotesSectionState();
}

class _EditorNotesSectionState extends State<EditorNotesSection> {
  List<EditorNote> _notes = const [];
  List<HeadingNote> _headings = const [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final h = await widget.db;
    if (h == null) return;
    final notes = await editorNotesOf(h, widget.hadithKey);
    final headings = await headingNotesOf(h, widget.hadithKey);
    if (mounted && (notes.isNotEmpty || headings.isNotEmpty)) {
      setState(() {
        _notes = notes;
        _headings = headings;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_notes.isEmpty && _headings.isEmpty) return const SizedBox.shrink();
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final theme = Theme.of(context).textTheme;
    final title = editorNotesHeading(widget.collection);
    final style = TextStyle(fontSize: size.arabicSize * 0.6, height: 1.8, color: pal.ink);
    return Padding(
      key: const ValueKey('editor_notes'),
      padding: const EdgeInsets.only(bottom: 18),
      // stretched: a short Arabic line starts at the right, as the long ones do; the English labels at the left
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(title, style: theme.labelMedium?.copyWith(color: pal.accent)),
          // the headings' notes first: the book's (its heading is not on this page, so it is shown), the chapter's
          for (final (i, h) in _headings.indexed) ...[
            const SizedBox(height: 6),
            Text(
              '${_label(h.note)}, on the ${h.kind == 'book' ? "book's" : "chapter's"} heading',
              key: ValueKey('heading_note_label_$i'),
              style: theme.bodySmall?.copyWith(color: pal.accent),
            ),
            if (h.kind == 'book' && h.heading.isNotEmpty)
              Text.rich(
                headingSpan(widget.vowels ? h.heading : withoutVowels(h.heading), [
                  h.note.mark,
                ], style.copyWith(color: pal.accent)),
                key: ValueKey('heading_note_heading_$i'),
                textDirection: TextDirection.rtl,
              ),
            for (final para in shamelaParagraphs(editorNoteShown(h.note.text)))
              Text.rich(
                shamelaSpan(widget.vowels ? para : withoutVowels(para), style, pal.accent, markers: false),
                textDirection: TextDirection.rtl,
              ),
          ],
          for (final (i, n) in _notes.indexed) ...[
            const SizedBox(height: 6),
            if (n.page != null)
              Text(
                _label(n),
                key: ValueKey('editor_note_label_$i'),
                style: theme.bodySmall?.copyWith(color: pal.accent),
              ),
            for (final para in shamelaParagraphs(editorNoteShown(n.text)))
              Text.rich(
                shamelaSpan(widget.vowels ? para : withoutVowels(para), style, pal.accent, markers: false),
                textDirection: TextDirection.rtl,
              ),
          ],
        ],
      ),
    );
  }

  String _label(EditorNote n) {
    if (n.page == null) return 'Note ${n.mark}';
    final (v, p) = volPage(n.page!);
    return 'Vol. $v, p. $p, note ${n.mark}';
  }
}
