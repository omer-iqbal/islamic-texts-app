import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../edits/label.dart';
import '../edits/overlay.dart';
import '../settings.dart';
import 'editions.dart';

/// A note's marker inside a translation's text: [^45], [^25a], [^2122-A].
final noteMarker = RegExp(r'\[\^(\d+(?:-?[A-Za-z])?)\]');

/// A translation of one ayah. Its note markers are small raised numbers; a
/// tap on one opens the note in a sheet. Text without markers is plain text.
class TranslationText extends StatelessWidget {
  const TranslationText(
    this.text, {
    super.key,
    required this.db,
    required this.editionId,
    required this.surah,
    required this.ayah,
    required this.style,
    this.prefix = '',
    this.rtl = false,
    this.align,
    this.onNote,
  });
  final String text, editionId, prefix;

  /// Opens a note (default: the note in the database, in a sheet).
  final void Function(String number)? onNote;
  final DatabaseExecutor db;
  final int surah, ayah;
  final TextStyle style;
  final bool rtl;
  final TextAlign? align;

  @override
  Widget build(BuildContext context) {
    final direction = rtl ? TextDirection.rtl : TextDirection.ltr;
    final markers = noteMarker.allMatches(text).toList();
    if (markers.isEmpty) return Text('$prefix$text', textDirection: direction, textAlign: align, style: style);
    final spans = <InlineSpan>[if (prefix.isNotEmpty) TextSpan(text: prefix)];
    var at = 0;
    for (final m in markers) {
      if (m.start > at) spans.add(TextSpan(text: text.substring(at, m.start)));
      spans.add(_marker(context, m[1]!));
      at = m.end;
    }
    if (at < text.length) spans.add(TextSpan(text: text.substring(at)));
    return Text.rich(
      TextSpan(children: spans),
      textDirection: direction,
      textAlign: align,
      style: style,
    );
  }

  /// The number, raised, in a box as tall as the line so that it is easy to
  /// tap without making the line taller.
  InlineSpan _marker(BuildContext context, String number) {
    final size = style.fontSize!;
    return WidgetSpan(
      alignment: PlaceholderAlignment.middle,
      // The number follows its word closely, as printed; the extra room to tap is after it.
      child: Directionality(
        textDirection: rtl ? TextDirection.rtl : TextDirection.ltr,
        child: Semantics(
          button: true,
          label: 'Note $number',
          excludeSemantics: true,
          child: GestureDetector(
            key: ValueKey('note_${editionId}_$surah:${ayah}_$number'),
            behavior: HitTestBehavior.opaque,
            onTap: () => onNote != null ? onNote!(number) : showNote(context, db, editionId, surah, ayah, number),
            child: Container(
              height: size * 1.4,
              constraints: BoxConstraints(minWidth: size),
              padding: EdgeInsetsDirectional.only(start: size * 0.05, end: size * 0.2),
              child: Align(
                alignment: AlignmentDirectional.topStart,
                widthFactor: 1, // as wide as the number, not as the line
                child: Text(
                  number,
                  textDirection: TextDirection.ltr,
                  style: TextStyle(
                    fontSize: size * 0.7,
                    height: 1.2,
                    fontWeight: FontWeight.w600,
                    color: Palette.of(context).accent,
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Opens note [number] of translation [editionId] in a sheet over the screen.
Future<void> showNote(
  BuildContext context,
  DatabaseExecutor db,
  String editionId,
  int surah,
  int ayah,
  String number,
) async {
  final note = await loadNote(db, editionId, surah, ayah, number);
  if (!context.mounted) return;
  await showModalBottomSheet<void>(
    context: context,
    showDragHandle: true,
    isScrollControlled: true,
    builder: (context) => DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.5,
      maxChildSize: 0.92,
      builder: (context, scroll) => _NoteSheet(number: number, note: note, at: '$surah:$ayah', scroll: scroll),
    ),
  );
}

class _NoteSheet extends StatelessWidget {
  const _NoteSheet({required this.number, required this.note, required this.at, required this.scroll});
  final String number, at;
  final Note? note;
  final ScrollController scroll;

  @override
  Widget build(BuildContext context) {
    final n = note;
    if (n == null) return _build(context, null, '');
    final edits = Edits.current;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) => _build(context, n, edits.note(n.editionId, n.surah, n.ayah, n.number, n.text)),
    );
  }

  /// [text]: the note's text as shown (the reader's waiting edit, if any).
  Widget _build(BuildContext context, Note? n, String text) {
    final theme = Theme.of(context).textTheme;
    final pal = Palette.of(context);
    final style = TextStyle(fontSize: 16 * Settings.of(context).englishScale, height: 1.5, color: pal.ink);
    return Directionality(
      textDirection: TextDirection.ltr,
      child: ListView(
        key: const ValueKey('note_sheet'),
        controller: scroll,
        padding: const EdgeInsets.fromLTRB(20, 0, 20, 32),
        children: [
          Text('Note $number  ·  ${n == null ? at : '${n.surah}:${n.ayah}'}', style: theme.titleMedium),
          if (n != null)
            PassageHeader(
              passage: Passage(
                kind: noteKind,
                editionId: n.editionId,
                surah: n.surah,
                ayah: n.ayah,
                part: n.number,
                text: text,
                title: '${n.surah}:${n.ayah} · Note $number · ${n.author}',
              ),
              label: Text('${n.author} · ${n.edition}', style: theme.labelMedium?.copyWith(color: pal.accent)),
            ),
          const SizedBox(height: 12),
          if (n == null)
            Text('This note is missing from the source this translation was taken from.', style: style)
          else
            for (final p in text.split('\n'))
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Text.rich(TextSpan(children: _emphasis(p)), style: style),
              ),
        ],
      ),
    );
  }
}

final _starred = RegExp(r'\*(\S[^*]*)\*');

/// A paragraph with its *emphasised* words in italics.
List<InlineSpan> _emphasis(String text) {
  final spans = <InlineSpan>[];
  var at = 0;
  for (final m in _starred.allMatches(text)) {
    spans
      ..add(TextSpan(text: text.substring(at, m.start)))
      ..add(
        TextSpan(
          text: m[1],
          style: const TextStyle(fontStyle: FontStyle.italic),
        ),
      );
    at = m.end;
  }
  return spans..add(TextSpan(text: text.substring(at)));
}
