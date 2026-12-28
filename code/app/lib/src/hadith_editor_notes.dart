/// The editor's notes a hadith cites (hadith_editor_note, written by hadith_shamela_db.py; issue 100):
/// Musnad Ahmad's footnotes by the al-Risala editors (al-Arna'ut and others), kept whole, and Sunan al-Darimi's
/// grading line by its editor Husayn Asad, which is all Shamela's copy gives of his notes
/// (code/docs/hadith-sources.md, "Musnad Ahmad and Sunan al-Darimi").
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'commentary.dart' show volPage;
import 'hadith_note.dart';
import 'settings.dart';
import 'shamela_text.dart';

/// One note: the page it is printed on ('V:P') and its mark ('1', '*'), or neither (a grading line).
class EditorNote {
  const EditorNote(this.page, this.mark, this.text);
  final String? page;
  final String mark, text;
}

/// The notes [hadithKey] cites, in the order it cites them; none where the build has no such table.
Future<List<EditorNote>> editorNotesOf(Database h, String hadithKey) async {
  final has = await h.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hadith_editor_note'");
  if (has.isEmpty) return const [];
  return [
    for (final r in await h.rawQuery(
      'SELECT page, mark, text FROM hadith_editor_note WHERE hadith_key = ? ORDER BY seq',
      [hadithKey],
    ))
      EditorNote(r['page'] as String?, r['mark'] as String, r['text'] as String),
  ];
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

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final h = await widget.db;
    if (h == null) return;
    final notes = await editorNotesOf(h, widget.hadithKey);
    if (mounted && notes.isNotEmpty) setState(() => _notes = notes);
  }

  @override
  Widget build(BuildContext context) {
    if (_notes.isEmpty) return const SizedBox.shrink();
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final theme = Theme.of(context).textTheme;
    final title = editorNotesHeading(widget.collection);
    final style = TextStyle(fontSize: size.arabicSize * 0.6, height: 1.8, color: pal.ink);
    return Padding(
      key: const ValueKey('editor_notes'),
      padding: const EdgeInsets.only(bottom: 18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: theme.labelMedium?.copyWith(color: pal.accent)),
          for (final (i, n) in _notes.indexed) ...[
            const SizedBox(height: 6),
            if (n.page != null)
              Text(
                () {
                  final (v, p) = volPage(n.page!);
                  return 'Vol. $v, p. $p, note ${n.mark}';
                }(),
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
}
