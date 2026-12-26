import 'package:flutter/gestures.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../edits/label.dart';
import '../edits/overlay.dart';
import '../pinch.dart';
import '../settings.dart';
import '../words/word_tags.dart';
import 'editions.dart';

export 'editions.dart' show noteMarker;

/// A translation of one ayah. Its note markers are small raised numbers; a
/// tap on one opens the note in a sheet. What is italic in the print is italic here. Its word-matching
/// tags are never shown. With
/// [colourOf], each stretch matched to an Arabic word takes that word's colour; a stretch
/// matched to a word in [lit] is lit up, a band of its colour behind it; with [onWord], a tap on
/// a matched stretch tells which one it is.
class TranslationText extends StatefulWidget {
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
    this.colourOf,
    this.lit = const {},
    this.onWord,
  });
  final String text, editionId, prefix;

  /// The colour of an Arabic word (null: matched words are not coloured).
  final Color Function(int word)? colourOf;

  /// The Arabic words lit up (word positions).
  final Set<int> lit;

  /// Told of a tap on a matched stretch.
  final void Function(WordSpan span)? onWord;

  /// Opens a note (default: the note in the database, in a sheet).
  final void Function(String number)? onNote;
  final DatabaseExecutor db;
  final int surah, ayah;
  final TextStyle style;
  final bool rtl;
  final TextAlign? align;

  @override
  State<TranslationText> createState() => _TranslationTextState();
}

/// How strongly a lit-up word's colour shows behind it.
const litAlpha = 0.22;

/// The band behind a lit-up word: its [colour] faint on the [paper], solid, so that where two
/// stretches of the band meet (at a space) they do not overlap darker.
Color litBand(Color colour, Color paper) => Color.alphaBlend(colour.withValues(alpha: litAlpha), paper);

/// The end of a text that a note's number must stay with: its last word, with a space typed after it.
final _lastWord = RegExp(r'[^\s\u2014-]*[^\S\n]*$');

/// The punctuation that closes a word or a sentence, which may stand after a note's number.
final _closing = RegExp(r"""[.,;:!?)\]'"\u2019\u201D\u00BB\u060C\u061B\u061F\u06D4]*""");

class _TranslationTextState extends State<TranslationText> {
  /// The tap handlers of the matched stretches, made again at each build.
  final _taps = <TapGestureRecognizer>[];

  void _dropTaps() {
    for (final r in _taps) {
      r.dispose();
    }
    _taps.clear();
  }

  @override
  void dispose() {
    _dropTaps();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    _dropTaps();
    final w = widget;
    final direction = w.rtl ? TextDirection.rtl : TextDirection.ltr;
    final tagged = TaggedText.parse(w.text);
    final text = tagged.plain;
    final shown = w.colourOf != null || w.onWord != null || w.lit.isNotEmpty;
    final matched = shown
        ? [
            for (final s in tagged.spans)
              if (s.kind == WordKind.match && s.end > s.start) s,
          ]
        : const <WordSpan>[];
    final markers = noteMarker.allMatches(text).toList();
    if (markers.isEmpty && matched.isEmpty && tagged.italics.isEmpty) {
      return Text('${w.prefix}$text', textDirection: direction, textAlign: w.align, style: w.style);
    }
    var spans = <InlineSpan>[if (w.prefix.isNotEmpty) TextSpan(text: w.prefix)];
    final pal = Palette.of(context);
    // The text from [from] to [to] in one style, cut where italics start or end.
    void put(int from, int to, [TextStyle? style, GestureRecognizer? onTap]) {
      void add(int a, int b, TextStyle? s) {
        if (a < b) spans.add(TextSpan(text: text.substring(a, b), style: s, recognizer: onTap));
      }

      var at = from;
      for (final (a, b) in tagged.italics) {
        if (b <= at || a >= to) continue;
        final start = a > at ? a : at, end = b < to ? b : to;
        add(at, start, style);
        add(start, end, (style ?? const TextStyle()).copyWith(fontStyle: FontStyle.italic));
        at = end;
      }
      add(at, to, style);
    }

    void open(String number) =>
        w.onNote != null ? w.onNote!(number) : showNote(context, w.db, w.editionId, w.surah, w.ayah, number);

    // Plain text from [from] to [to], cut where a matched stretch starts or ends. With [note], a tap on it
    // opens that note.
    void plain(int from, int to, {String? note}) {
      final noteTap = note == null || from >= to ? null : (TapGestureRecognizer()..onTap = () => open(note));
      if (noteTap != null) _taps.add(noteTap);
      var at = from;
      for (final s in matched) {
        if (s.end <= at || s.start >= to) continue;
        if (s.start > at) put(at, s.start, null, noteTap);
        final end = s.end < to ? s.end : to;
        final colour = w.colourOf?.call(s.first!);
        final lit = s.positions.any(w.lit.contains);
        final onWord = w.onWord;
        final wordTap = onWord == null || noteTap != null ? null : (TapGestureRecognizer()..onTap = () => onWord(s));
        if (wordTap != null) _taps.add(wordTap);
        put(
          s.start > at ? s.start : at,
          end,
          colour == null && !lit
              ? null
              : TextStyle(color: colour, backgroundColor: lit ? litBand(colour ?? pal.accent, pal.paper) : null),
          noteTap ?? wordTap,
        );
        at = end;
      }
      put(at, to, null, noteTap);
    }

    // A line may end before any box in a text. So that a number stays on the line of its word (issue 87), the
    // word, its numbers and the punctuation after them are one box.
    var at = 0;
    for (var i = 0; i < markers.length;) {
      final word = at + _lastWord.firstMatch(text.substring(at, markers[i].start))!.start;
      plain(at, word);
      final line = spans;
      spans = [];
      at = word;
      while (i < markers.length && (spans.isEmpty || markers[i].start == at)) {
        plain(at, markers[i].start);
        spans.add(_marker(context, markers[i][1]!, open));
        final end = _closing.matchAsPrefix(text, markers[i].end)!.end;
        plain(markers[i].end, end, note: markers[i][1]);
        at = end;
        i++;
      }
      line.add(
        WidgetSpan(
          alignment: PlaceholderAlignment.baseline,
          baseline: TextBaseline.alphabetic,
          // The text around it scales the box, so not its own text again.
          child: MediaQuery.withNoTextScaling(
            child: Text.rich(
              TextSpan(children: spans),
              textDirection: direction,
              style: w.style,
            ),
          ),
        ),
      );
      spans = line;
      // A line with nothing but the box would be spaced otherwise than the text's: a space of no width makes it one.
      final starts = word == 0 ? w.prefix.isEmpty : text[word - 1] == '\n';
      if (starts && (at == text.length || text[at] == '\n')) spans.add(const TextSpan(text: '\u200B'));
      // The number is narrow: the space after it opens the note too.
      if (at < text.length && text[at] == ' ') {
        plain(at, at + 1, note: markers[i - 1][1]);
        at++;
      }
    }
    plain(at, text.length);
    return Text.rich(
      TextSpan(children: spans),
      textDirection: direction,
      textAlign: w.align,
      style: w.style,
    );
  }

  /// The number, raised, in a box as tall as the line so that it is easy to tap without making the line
  /// taller, and no wider than the number, so that the punctuation after it follows closely, as printed
  /// (issue 106). A tap on that punctuation, or on the space after it, opens the note as well.
  InlineSpan _marker(BuildContext context, String number, void Function(String number) open) {
    final w = widget;
    final size = w.style.fontSize!;
    return WidgetSpan(
      alignment: PlaceholderAlignment.middle,
      child: Directionality(
        textDirection: w.rtl ? TextDirection.rtl : TextDirection.ltr,
        child: Semantics(
          button: true,
          label: 'Note $number',
          excludeSemantics: true,
          child: GestureDetector(
            key: ValueKey('note_${w.editionId}_${w.surah}:${w.ayah}_$number'),
            behavior: HitTestBehavior.opaque,
            onTap: () => open(number),
            child: Container(
              height: size * 1.4,
              padding: EdgeInsets.symmetric(horizontal: size * 0.05),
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
      builder: (context, scroll) => PinchTextSize(
        child: EdgeTaps(
          margin: 20,
          child: _NoteSheet(
            number: number,
            note: note,
            verse: (editionId: editionId, surah: surah, ayah: ayah),
            scroll: scroll,
          ),
        ),
      ),
    ),
  );
}

class _NoteSheet extends StatelessWidget {
  const _NoteSheet({required this.number, required this.note, required this.verse, required this.scroll});
  final String number;

  /// The verse whose marker opened the note: its verification covers the note.
  final VerseOfNote verse;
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
          Text(
            'Note $number  ·  ${n == null ? '${verse.surah}:${verse.ayah}' : '${n.surah}:${n.ayah}'}',
            style: theme.titleMedium,
          ),
          if (n != null)
            PassageHeader(
              passage: Passage(
                kind: noteKind,
                editionId: n.editionId,
                surah: n.surah,
                ayah: n.ayah,
                part: n.number,
                verse: verse,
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
