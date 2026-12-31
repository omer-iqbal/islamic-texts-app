/// The editor of one own translation (design: code/docs/reviewed-edits.md, "My
/// translations"): the text, with "Add a note" putting a marker at the cursor, a field
/// for each note in the order of its marker, and the state. Saved, the markers are
/// numbered 1, 2, 3 in order; a note whose marker was deleted goes.
library;

import 'package:material_ui/material_ui.dart';

import '../page_bar.dart';
import '../pinch.dart';
import '../settings.dart';
import '../urdu.dart';
import 'editor.dart';
import 'markers.dart';
import '../words/word_tags.dart';
import 'own.dart';
import 'overlay.dart';

class OwnEditorScreen extends StatefulWidget {
  const OwnEditorScreen({
    super.key,
    required this.edition,
    required this.at,
    required this.title,
    required this.base,
    required this.shown,
  });
  final OwnEdition edition;
  final OwnPlace at;
  final String title;

  /// The app's own text of this place, and the text shown (with the reader's waiting edits).
  final OwnText base, shown;

  @override
  State<OwnEditorScreen> createState() => _OwnEditorScreenState();
}

class _OwnEditorScreenState extends State<OwnEditorScreen> {
  // Edited without its word-matching tags; they are carried over on save.
  late final MarkerController _text = MarkerController.of(stripWordTags(widget.shown.text ?? ''), numbered: true);
  late final Map<String, TextEditingController> _notes = {
    for (final l in _text.labels) l: TextEditingController(text: widget.shown.notes[l] ?? ''),
  };
  late String _status = widget.shown.status;
  var _added = 0;
  var _dirty = false, _saved = false;
  String? _problem;

  @override
  void initState() {
    super.initState();
    _text.addListener(_changed);
  }

  @override
  void dispose() {
    _text.dispose();
    for (final c in _notes.values) {
      c.dispose();
    }
    super.dispose();
  }

  void _changed() {
    if (!mounted) return;
    setState(() {
      _dirty = true;
      _problem = null;
    });
  }

  void _addNote() {
    final label = 'new${++_added}';
    _notes[label] = TextEditingController();
    _text.insertMarker(label);
  }

  Future<void> _save() async {
    final labels = _text.labels;
    final number = {for (final (i, l) in labels.indexed) l: '${i + 1}'};
    final text = carryTags(
      widget.shown.text ?? '',
      showMarkers(_text.text, [for (final l in labels) number[l]!]).trim(),
    );
    final notes = {for (final l in labels) number[l]!: _notes[l]!.text.trim()};
    String? problem = text.isEmpty ? null : textProblem(text, paragraphs: true);
    for (final MapEntry(key: n, value: t) in notes.entries) {
      problem ??= t.isEmpty
          ? 'Write note $n, or delete its marker.'
          : textProblem(t)?.replaceFirst('The text', 'Note $n');
    }
    if (problem != null) {
      setState(() => _problem = problem);
      return;
    }
    final e = widget.edition.id, at = widget.at, base = widget.base;
    await Edits.current.saveOwn([
      OwnSave(at.textKind, e, at.place, base: base.text, text: text, status: _status, baseStatus: base.status),
      for (final n in {...base.notes.keys, ...widget.shown.notes.keys, ...notes.keys})
        OwnSave(at.noteKind, e, at.place, part: n, base: base.notes[n], text: notes[n] ?? ''),
    ]);
    _saved = true;
    if (!mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    final error = Edits.current.exportError;
    Navigator.of(context).pop();
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          error == null ? 'Saved' : 'Saved. The copy for the computer failed: $error',
          textDirection: TextDirection.ltr,
        ),
      ),
    );
  }

  /// Leaving with unsaved changes asks first.
  Future<void> _leave() async {
    final go = await showDialog<bool>(
      context: context,
      builder: (context) => Directionality(
        textDirection: TextDirection.ltr,
        child: AlertDialog(
          title: const Text('Discard your changes?'),
          actions: [
            TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Keep editing')),
            FilledButton(
              key: const ValueKey('own_discard'),
              onPressed: () => Navigator.of(context).pop(true),
              child: const Text('Discard'),
            ),
          ],
        ),
      ),
    );
    if ((go ?? false) && mounted) {
      setState(() => _saved = true);
      Navigator.of(context).pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final ed = widget.edition;
    final style = ed.urdu
        ? urduStyle(scale: size.englishScale, color: pal.ink)
        : TextStyle(fontSize: 16 * size.englishScale, height: 1.5, color: pal.ink);
    final direction = ed.rtl ? TextDirection.rtl : TextDirection.ltr;
    final labels = _text.labels;
    return PopScope(
      canPop: !_dirty || _saved,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _leave();
      },
      child: Directionality(
        textDirection: TextDirection.ltr,
        child: PinchTextSize(
          child: Scaffold(
            appBar: PageBar(title: Text(widget.title, overflow: TextOverflow.ellipsis)),
            body: ListView(
              key: const ValueKey('own_editor'),
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
              children: [
                TextField(
                  key: const ValueKey('own_editor_text'),
                  controller: _text,
                  maxLines: null,
                  minLines: 3,
                  keyboardType: TextInputType.multiline,
                  textDirection: direction,
                  style: style,
                  decoration: const InputDecoration(border: OutlineInputBorder(), hintText: 'Your translation'),
                ),
                Align(
                  alignment: Alignment.centerLeft,
                  child: TextButton.icon(
                    key: const ValueKey('own_add_note'),
                    icon: const Icon(Icons.add, size: 18),
                    label: const Text('Add a note at the cursor'),
                    onPressed: _addNote,
                  ),
                ),
                for (final (i, l) in labels.indexed) ...[
                  Text('Note ${i + 1}', style: Theme.of(context).textTheme.labelMedium),
                  const SizedBox(height: 4),
                  TextField(
                    key: ValueKey('own_editor_note_${i + 1}'),
                    controller: _notes[l],
                    maxLines: null,
                    keyboardType: TextInputType.multiline,
                    textDirection: direction,
                    style: style,
                    decoration: const InputDecoration(border: OutlineInputBorder()),
                    onChanged: (_) => _changed(),
                  ),
                  const SizedBox(height: 12),
                ],
                const SizedBox(height: 8),
                SegmentedButton<String>(
                  key: const ValueKey('own_status'),
                  showSelectedIcon: false,
                  segments: [
                    for (final MapEntry(key: k, value: name) in ownStatuses.entries)
                      ButtonSegment(
                        value: k,
                        label: Text(name, key: ValueKey('own_status_$k')),
                      ),
                  ],
                  selected: {_status},
                  onSelectionChanged: (s) {
                    _status = s.first;
                    _changed();
                  },
                ),
                if (_problem != null)
                  Padding(
                    padding: const EdgeInsets.only(top: 12),
                    child: Text(
                      _problem!,
                      key: const ValueKey('own_editor_problem'),
                      style: TextStyle(color: Theme.of(context).colorScheme.error),
                    ),
                  ),
                const SizedBox(height: 16),
                FilledButton(key: const ValueKey('own_editor_save'), onPressed: _save, child: const Text('Save')),
                const SizedBox(height: 8),
                Text(
                  'Empty, saved, it deletes your translation. A note goes with its marker.',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
