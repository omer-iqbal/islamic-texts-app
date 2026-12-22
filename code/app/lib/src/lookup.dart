import 'package:flutter/gestures.dart' show kLongPressTimeout, kTouchSlop;
import 'package:flutter/rendering.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'app.dart' show SlideFromRight;
import 'content.dart';
import 'word.dart';

/// Looking up a word of a text that has no word analysis of its own (the tafsirs, Fath al-Bari,
/// Lisan): the word is matched, when the reader taps it, against every analysed hadith word
/// (hadith.sqlite's word_form, built by code/pipeline/word_forms.py), and the Word screen shows
/// the analyses it matches. Nothing about the looked-up text is stored.
///
/// The two spellings below must stay the same as word_forms.py's; the tests of both check the
/// same cases.

/// The word with its vowels, spelled one way: no tatweel, wasla alif as alif, alif maqsura as
/// ya, a letter with a combining madda or hamza as the one letter.
String normalized(String word) {
  var w = word.replaceAll('\u0640', '').replaceAll('\u0671', '\u0627').replaceAll('\u0649', '\u064A');
  for (final (a, b) in _compose) {
    w = w.replaceAll(a, b);
  }
  return w;
}

const _compose = [
  ('\u0627\u0653', '\u0622'),
  ('\u0627\u0654', '\u0623'),
  ('\u0627\u0655', '\u0625'),
  ('\u0648\u0654', '\u0624'),
  ('\u064A\u0654', '\u0626'),
];

/// The letters alone: no vowels or marks, every alif with hamza or madda as a plain alif, alif
/// maqsura as ya.
String bare(String word) =>
    normalized(word).replaceAll(_marks, '').replaceAll(RegExp('[\u0622\u0623\u0625\u0671]'), '\u0627');

final _marks = RegExp('[\u064B-\u0655\u0670\u0640\u06E1\u06E5\u06E6]');

/// The Arabic word in [s], without the punctuation or digits around it; '' when there is none.
String arabicWord(String s) {
  final m = RegExp('[\u0621-\u0655\u0670\u0671\u06E1\u06E5\u06E6]+').firstMatch(s);
  return m == null ? '' : m[0]!;
}

const _conj = ['\u0648', '\u0641']; // wa, fa
const _prep = ['\u0628', '\u0644', '\u0643', '\u0633']; // bi, li, ka, sa
const _suffixes = [
  '\u0647\u0645\u0627', '\u0643\u0645\u0627', // -huma, -kuma
  '\u0647\u0627', '\u0647\u0645', '\u0647\u0646', '\u0643\u0645', '\u0643\u0646', '\u0646\u0627', '\u0646\u064A',
  '\u0647', '\u0643', '\u064A',
];

/// The stems a bare word may have, in the order tried: the word itself, then without wa- or fa-,
/// then without bi-, li-, ka- or sa-, then without the article; each also without a pronoun
/// ending (a ta before the ending read as ta marbuta too).
List<String> stemsOf(String b) {
  final heads = [b];
  if (b.length > 3 && _conj.contains(b[0])) heads.add(b.substring(1));
  for (final x in [...heads]) {
    if (x.length > 3 && _prep.contains(x[0])) heads.add(x.substring(1));
  }
  for (final x in [...heads]) {
    if (x.length > 3 && (x.startsWith('\u0627\u0644') || x.startsWith('\u0644\u0644'))) heads.add(x.substring(2));
  }
  final out = <String>[];
  for (final x in heads) {
    out.add(x);
    for (final s in _suffixes) {
      if (x.endsWith(s) && x.length - s.length >= 2) {
        final stem = x.substring(0, x.length - s.length);
        out.add(stem);
        if (stem.endsWith('\u062A')) out.add('${stem.substring(0, stem.length - 1)}\u0629');
      }
    }
  }
  return [
    for (final (i, s) in out.indexed)
      if (out.indexOf(s) == i) s,
  ];
}

/// What a tapped word matched: its hadith_analysis ids, most often given first, and how it
/// matched ('v' with its vowels, 'b' its letters, 's' a stem after taking off prefixes and endings).
class Lookup {
  const Lookup(this.word, this.analyses, this.how);
  final String word;
  final List<int> analyses;
  final String how;
}

/// What the Word screen says first about a looked-up word.
const lookupNote =
    'Looked up by its spelling among the analysed words of the hadith collections: the text may '
    'mean another reading.';

/// The readings shown for one looked-up word, at most.
const maxReadings = 5;

/// [word] matched against hadith.sqlite's word_form; null when nothing matches.
Future<Lookup?> lookUp(Database hadith, String word) async {
  final w = arabicWord(word);
  final b = bare(w);
  if (b.length < 2) return null;
  final tries = [('v', normalized(w)), ('b', b), for (final s in stemsOf(b)) ('s', s)];
  for (final (kind, form) in tries) {
    final r = await hadith.rawQuery('SELECT analyses FROM word_form WHERE kind = ? AND form = ?', [kind, form]);
    if (r.isEmpty) continue;
    final ids = [for (final a in (r.first['analyses'] as String).split(' ')) int.parse(a.split('*').first)]
        .take(maxReadings)
        .toList();
    return Lookup(w, ids, kind);
  }
  return null;
}

/// The Word screen's key of a looked-up word: "lookup:", the analysis id, ":" and the word as
/// written in the text it was tapped in.
String lookupKey(int analysis, String word) => 'lookup:$analysis:$word';
bool isLookupWord(String key) => key.startsWith('lookup:');
(int analysis, String word) splitLookupKey(String key) {
  final rest = key.substring('lookup:'.length);
  final i = rest.indexOf(':');
  return (int.parse(rest.substring(0, i)), rest.substring(i + 1));
}

/// The word of [paragraph]'s text at [local], a point in it; '' between words or beside the text.
String wordAt(RenderParagraph paragraph, Offset local) {
  final text = paragraph.text.toPlainText(includeSemanticsLabels: false);
  final pos = paragraph.getPositionForOffset(local);
  final range = paragraph.getWordBoundary(pos);
  if (range.start < 0 || range.end > text.length || range.isCollapsed) return '';
  final boxes = paragraph.getBoxesForSelection(TextSelection(baseOffset: range.start, extentOffset: range.end));
  if (!boxes.any((b) => b.toRect().inflate(2).contains(local))) return '';
  return arabicWord(text.substring(range.start, range.end));
}

/// A paragraph of a text without its own word analysis: a tap on a word gives the word to
/// [onWord]. Buttons inside the paragraph (a footnote marker) keep their own taps.
///
/// The tap is read from the pointer, not won in the gesture arena: inside a [LookupArea] the
/// selection's own recognizers take every tap. A tap is one finger, put down and lifted within
/// [kLongPressTimeout] without moving more than [kTouchSlop]; while a selection is showing, a tap
/// only clears it.
class LookupText extends StatefulWidget {
  const LookupText(this.span, {super.key, required this.onWord, this.textAlign});
  final InlineSpan span;
  final WordLookup? onWord;
  final TextAlign? textAlign;

  @override
  State<LookupText> createState() => _LookupTextState();
}

class _LookupTextState extends State<LookupText> {
  final _text = GlobalKey();
  int? _pointer; // the finger that may be tapping
  Offset _downAt = Offset.zero;
  Duration _downTime = Duration.zero;
  int _down = 0; // fingers down on this paragraph

  void _up(PointerUpEvent e) {
    _down = _down > 0 ? _down - 1 : 0;
    if (e.pointer != _pointer) return;
    _pointer = null;
    final onWord = widget.onWord;
    if (onWord == null || e.timeStamp - _downTime > kLongPressTimeout) return;
    if (LookupArea._selecting(context)) return;
    final p = _paragraph();
    if (p == null) return;
    final w = wordAt(p, p.globalToLocal(e.position));
    if (w.isNotEmpty) onWord(context, w);
  }

  /// The text's paragraph: inside a selection area the text's own render object is a mouse region
  /// around it.
  RenderParagraph? _paragraph() {
    RenderParagraph? found;
    void visit(RenderObject o) {
      if (found != null) return;
      if (o is RenderParagraph) {
        found = o;
      } else {
        o.visitChildren(visit);
      }
    }

    final root = _text.currentContext?.findRenderObject();
    if (root != null) visit(root);
    return found;
  }

  @override
  Widget build(BuildContext context) {
    final text = Text.rich(widget.span, key: _text, textDirection: TextDirection.rtl, textAlign: widget.textAlign);
    if (widget.onWord == null) return text;
    return Listener(
      onPointerDown: (e) {
        _down++;
        _pointer = _down == 1 ? e.pointer : null;
        _downAt = e.position;
        _downTime = e.timeStamp;
      },
      onPointerMove: (e) {
        if (e.pointer == _pointer && (e.position - _downAt).distance > kTouchSlop) _pointer = null;
      },
      onPointerUp: _up,
      onPointerCancel: (e) {
        _down = _down > 0 ? _down - 1 : 0;
        _pointer = null;
      },
      child: text,
    );
  }
}

/// The selection menu's items: "Look up" first, then [others] (copy, select all, and the phone's own
/// actions, which on Android may be many: Look up last went into the overflow, behind them).
List<ContextMenuButtonItem> lookupMenuItems(List<ContextMenuButtonItem> others, String word, VoidCallback onLookUp) => [
  if (word.isNotEmpty) ContextMenuButtonItem(label: 'Look up', onPressed: onLookUp),
  ...others,
];

/// A long text's selection menu: "Look up" for the first Arabic word of the selection, then copy and
/// select all. [selected] is the selection's text, kept by the SelectionArea's onSelectionChanged.
Widget lookupMenu(
  BuildContext context,
  SelectableRegionState region,
  String Function() selected,
  void Function(String word) onWord,
) {
  final word = arabicWord(selected());
  return AdaptiveTextSelectionToolbar.buttonItems(
    anchors: region.contextMenuAnchors,
    buttonItems: lookupMenuItems(region.contextMenuButtonItems, word, () {
      region.hideToolbar();
      onWord(word);
    }),
  );
}

/// What a screen calls with a word the reader picked: [lookupIn] gives the app's.
typedef WordLookup = void Function(BuildContext context, String word);

/// The app's [WordLookup]: [openLookup] in [content].
WordLookup lookupIn(Content content) =>
    (context, word) => openLookup(context, content, word);

/// Opens the Word screen for [word], a page for each reading it matched (most often given first);
/// a message when nothing matches.
Future<void> openLookup(BuildContext context, Content content, String word) async {
  final h = await content.hadith();
  final found = h == null ? null : await lookUp(h, word);
  if (!context.mounted) return;
  if (found == null) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        const SnackBar(
          content: Text('No analysed word has this spelling.', textDirection: TextDirection.ltr),
          duration: Duration(seconds: 2),
        ),
      );
    return;
  }
  await Navigator.of(context).push(
    SlideFromRight(
      (_) =>
          WordScreen(content: content, wordKeys: [for (final a in found.analyses) lookupKey(a, found.word)], index: 0),
    ),
  );
}

/// A long text in which the reader can select and copy, with "Look up" in the selection menu;
/// [onWord] null: copy only.
class LookupArea extends StatefulWidget {
  const LookupArea({super.key, required this.onWord, required this.child});
  final WordLookup? onWord;
  final Widget child;

  /// Whether a selection is showing in the [LookupArea] around [context].
  static bool _selecting(BuildContext context) =>
      context.findAncestorStateOfType<_LookupAreaState>()?._selected.isNotEmpty ?? false;

  @override
  State<LookupArea> createState() => _LookupAreaState();
}

class _LookupAreaState extends State<LookupArea> {
  String _selected = '';

  @override
  Widget build(BuildContext context) {
    final onWord = widget.onWord;
    return SelectionArea(
      onSelectionChanged: (c) => _selected = c?.plainText ?? '',
      contextMenuBuilder: (menuContext, region) => onWord == null
          ? AdaptiveTextSelectionToolbar.selectableRegion(selectableRegionState: region)
          : lookupMenu(menuContext, region, () => _selected, (w) => onWord(context, w)),
      child: widget.child,
    );
  }
}
