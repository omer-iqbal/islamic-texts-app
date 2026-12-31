/// The editor of one passage (design: code/docs/reviewed-edits.md, "Editor"): the text in
/// pieces, each marker one raised label, the printed copy, and two ways to save. A note is only saved:
/// it is verified with its verse, from the verse's menu.
library;

import 'package:material_ui/material_ui.dart';

import '../page_bar.dart';
import '../settings.dart';
import '../urdu.dart';
import 'label.dart';
import 'markers.dart';
import 'overlay.dart';
import '../words/word_tags.dart';
import 'pieces.dart';
import 'verifier.dart';

/// What a file of data/text/ cannot hold, in words for the reader (null: nothing).
/// The same rules as apply_edits.py's `fits`.
///
/// [paragraphs]: of a translation, whose line breaks are the print's lines, so that one empty line starts a paragraph.
String? textProblem(String text, {bool paragraphs = false}) {
  if (text.trim().isEmpty) return 'The text is empty.';
  if (stripWordTags(text).contains('<')) return 'Remove the "<": it would start a word-matching tag.';
  if (!paragraphs && text.contains('\n\n')) return 'Remove the empty line: paragraphs are separated by one line break.';
  if (text.contains('\n\n\n')) return 'Leave only one empty line between two paragraphs.';
  if (text.startsWith('\n') || text.endsWith('\n')) return 'Remove the empty line at the start or the end.';
  final lines = text.split('\n');
  if (lines.contains(r'\')) return r'Remove the line that has only "\".';
  if (lines.any((l) => l != l.trim())) return 'Remove the spaces at the start or end of a line.';
  if (lines.any((l) => l.startsWith('## ') || RegExp(r'^\[\^[^\]\s]+\]: ').hasMatch(l))) {
    return 'A line cannot start with "## " or with a note marker and a colon.';
  }
  return null;
}

class EditorScreen extends StatefulWidget {
  const EditorScreen({super.key, required this.passage});
  final Passage passage;

  @override
  State<EditorScreen> createState() => _EditorScreenState();
}

class _EditorScreenState extends State<EditorScreen> {
  List<MarkerController>? _pieces;
  final _print = TextEditingController();

  /// The text as loaded, with its word-matching tags; [_start] too. The reader edits it
  /// without them, and the tags are carried over to the edited text.
  String _start = '';
  bool _fromDraft = false, _saved = false;
  String? _problem;

  Passage get p => widget.passage;
  bool get _isNote => p.kind == noteKind;

  /// The app's text when the edit began; null: a note that is being written.
  String? get _base => p.text.isEmpty ? null : p.text;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final edits = Edits.current;
    final draft = (await edits.draftOf(p.kind, p.editionId, p.place, p.part))?.draft;
    _print.text = await edits.printFor(p.editionId);
    if (_print.text.isEmpty && p.kind == hadithTextKind) _print.text = p.print;
    final text = draft ?? p.text;
    if (!mounted) return;
    setState(() {
      _fromDraft = draft != null;
      _start = text;
      _pieces = [for (final piece in pieces(stripWordTags(text))) MarkerController.of(piece)];
    });
  }

  @override
  void dispose() {
    for (final c in _pieces ?? const <MarkerController>[]) {
      c.dispose();
    }
    _print.dispose();
    super.dispose();
  }

  String get _text => carryTags(_start, _pieces!.map((c) => c.markedText).join());

  Future<void> _save({required bool verified}) async {
    final text = _text;
    final problem = textProblem(text, paragraphs: p.kind == translationKind);
    if (problem != null) {
      setState(() => _problem = problem);
      return;
    }
    final print = _print.text.trim();
    if (verified && print.isEmpty) {
      setState(() => _problem = 'Name the printed copy you checked it against.');
      return;
    }
    if (verified && !await ensureVerifier(context)) return;
    if (!mounted) return;
    final edits = Edits.current;
    await edits.saveAt(
      p.kind,
      p.editionId,
      p.place,
      part: p.part,
      base: _base,
      text: text,
      verified: verified,
      print: print.isEmpty ? null : print,
    );
    _saved = true;
    if (!mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    Navigator.of(context).pop();
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          edits.exportError == null
              ? (verified ? 'Saved and verified' : 'Saved')
              : 'Saved. The copy for the computer failed: ${edits.exportError}',
          textDirection: TextDirection.ltr,
        ),
      ),
    );
  }

  /// Leaving without saving keeps the typing as a draft (not shown, not sent).
  Future<void> _keepDraft() async {
    if (_saved || _pieces == null) return;
    final text = _text;
    if (text == _start) return;
    await Edits.current.saveDraft(p.kind, p.editionId, p.place, part: p.part, base: _base, draft: text);
  }

  Future<void> _discardDraft() async {
    await Edits.current.clearDraft(p.kind, p.editionId, p.place, p.part);
    if (!mounted) return;
    for (final c in _pieces!) {
      c.dispose();
    }
    setState(() {
      _fromDraft = false;
      _start = p.text;
      _pieces = [for (final piece in pieces(stripWordTags(p.text))) MarkerController.of(piece)];
    });
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final style = p.urdu
        ? urduStyle(scale: size.englishScale, color: pal.ink)
        : p.kind == hadithTextKind
        ? TextStyle(fontFamily: arabicFallback, fontSize: size.arabicSize * 0.85, height: 1.9, color: pal.ink)
        : TextStyle(fontSize: (p.rtl ? 18 : 16) * size.englishScale, height: 1.5, color: pal.ink);
    final pieces = _pieces;
    return PopScope(
      onPopInvokedWithResult: (didPop, _) {
        if (didPop) _keepDraft();
      },
      child: Directionality(
        textDirection: TextDirection.ltr,
        child: Scaffold(
          appBar: PageBar(title: Text(p.title, overflow: TextOverflow.ellipsis)),
          body: pieces == null
              ? const SizedBox.expand()
              : ListView(
                  key: const ValueKey('editor'),
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
                  children: [
                    if (_fromDraft)
                      Row(
                        children: [
                          const Expanded(child: Text('Your unsaved typing from last time.')),
                          TextButton(onPressed: _discardDraft, child: const Text('Start again')),
                        ],
                      ),
                    for (final (i, c) in pieces.indexed) ...[
                      if (pieces.length > 1)
                        Text('Part ${i + 1} of ${pieces.length}', style: Theme.of(context).textTheme.labelSmall),
                      TextField(
                        key: ValueKey('editor_piece_$i'),
                        controller: c,
                        maxLines: null,
                        keyboardType: TextInputType.multiline,
                        textDirection: p.rtl ? TextDirection.rtl : TextDirection.ltr,
                        style: style,
                        decoration: const InputDecoration(border: OutlineInputBorder()),
                        onChanged: (_) => setState(() => _problem = null),
                      ),
                      const SizedBox(height: 12),
                    ],
                    if (!_isNote)
                      TextField(
                        key: const ValueKey('editor_print'),
                        controller: _print,
                        decoration: const InputDecoration(
                          labelText: 'Printed copy',
                          hintText: 'Publisher and year, or the scan you read',
                        ),
                      ),
                    if (_problem != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 12),
                        child: Text(
                          _problem!,
                          key: const ValueKey('editor_problem'),
                          style: TextStyle(color: Theme.of(context).colorScheme.error),
                        ),
                      ),
                    const SizedBox(height: 16),
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton(
                            key: const ValueKey('editor_save'),
                            onPressed: () => _save(verified: false),
                            child: const Text('Save'),
                          ),
                        ),
                        if (!_isNote) ...[
                          const SizedBox(width: 12),
                          Expanded(
                            child: FilledButton(
                              key: const ValueKey('editor_save_verified'),
                              onPressed: () => _save(verified: true),
                              child: const Text('Save as verified'),
                            ),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      _isNote
                          ? 'Save keeps your correction. A verse is verified together with its notes: after a '
                                'correction, mark the verse as verified again from its own menu.'
                          : 'Save keeps your correction. Save as verified also records that the whole '
                                'passage${p.withNotes ? ', with its notes,' : ''} matches the printed copy.'
                                '${p.kind == translationKind ? " A line break is a line of the print; an empty line starts a new paragraph." : ''}'
                                '${p.kind == hadithTextKind ? ' A line break starts a new line, as in the print. The '
                                          'text is whole here: also the numbers and marks that the hadith page can hide.' : ''}',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ),
        ),
      ),
    );
  }
}
