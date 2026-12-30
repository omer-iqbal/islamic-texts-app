/// Word-by-word matching tags in a translation (code/docs/word-matching.md):
///
///     <w n="1">Thee</w> <w n="2">do we worship</w>,[^21] <w n="3,5">and Thine</w> <added>is</added>
///
/// The stored text keeps its tags; every screen shows it without them ([stripWordTags]). The same
/// reading as code/pipeline/word_tags.py. `<i>zakat</i>` is italic in the print: part of the text, not of the
/// matching. It may stand inside one of the other tags and holds none of them. `__z__uhr` has a letter that is
/// underlined in the print: the two lines on each side are text to the editor and the matching, and no reader sees
/// them ([TaggedText.shown]).
library;

import 'dart:typed_data';

import 'package:flutter/gestures.dart';
import 'package:material_ui/material_ui.dart';

final RegExp _tag = RegExp(r'<(/?)(w|added|grammar|hadhf|i)((?: n="[^"]*")?)(/?)>');
final RegExp _spec = RegExp(r'^\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*$');

/// [grammar]: English words that English grammar needs, for no Arabic word. [added]: the same with
/// no reason given, read but no longer offered (the reader, 2026-12-23: always give a reason).
enum WordKind { match, untranslated, added, grammar, hadhf }

/// One tagged stretch of the text without tags: [start]..[end] (empty for an untranslated word).
@immutable
class WordSpan {
  const WordSpan(this.kind, this.words, this.start, this.end);
  final WordKind kind;

  /// The Arabic word positions it stands for, as (first, last) ranges; empty for added, grammar, hadhf.
  final List<(int, int)> words;
  final int start, end;

  /// The first Arabic word: the one that gives the stretch its colour.
  int? get first => words.isEmpty ? null : words.first.$1;

  Iterable<int> get positions sync* {
    for (final (lo, hi) in words) {
      for (var n = lo; n <= hi; n++) {
        yield n;
      }
    }
  }

  String get spec => words.map((r) => r.$1 == r.$2 ? '${r.$1}' : '${r.$1}-${r.$2}').join(',');

  WordSpan at(int start, int end) => WordSpan(kind, words, start, end);

  @override
  bool operator ==(Object other) =>
      other is WordSpan && other.kind == kind && other.start == start && other.end == end && other.spec == spec;

  @override
  int get hashCode => Object.hash(kind, spec, start, end);

  @override
  String toString() => 'WordSpan(${kind.name} $spec $start-$end)';
}

/// Letters underlined in the print, between two lines on each side (issue 133). Letters only: the web's copy of one
/// translation has the two lines for a dash.
final RegExp underlinedLetters = RegExp(r'__([\p{L}\p{M}]+)__', unicode: true);

/// A stretch of a text: from its start to its end.
typedef Stretch = (int, int);

/// A translation read: its text without tags, its matched stretches and its italic ones, each in order.
@immutable
class TaggedText {
  const TaggedText(this.plain, this.spans, [this.italics = const [], this.underlines = const []]);
  final String plain;
  final List<WordSpan> spans;
  final List<Stretch> italics;

  /// The underlined letters; only [shown] has them.
  final List<Stretch> underlines;

  /// The text as a reader sees it, its underlined letters without the lines around them.
  TaggedText get shown {
    final found = underlinedLetters.allMatches(plain).toList();
    if (found.isEmpty) return this;
    final cuts = [
      for (final m in found) ...[m.start, m.end - 2],
    ]; // two characters go at each
    int to(int at) => at - cuts.fold(0, (n, c) => n + (at - c).clamp(0, 2));
    return TaggedText(
      plain.replaceAllMapped(underlinedLetters, (m) => m[1]!),
      [for (final s in spans) s.at(to(s.start), to(s.end))],
      [for (final (a, b) in italics) (to(a), to(b))],
      [for (final m in found) (to(m.start), to(m.end))],
    );
  }

  /// The characters [from]..[to] in [style], cut where italics or an underline start or end.
  List<InlineSpan> looks(int from, int to, {TextStyle? style, GestureRecognizer? onTap}) {
    final out = <InlineSpan>[];
    final cuts = {
      from,
      to,
      for (final (a, b) in italics.followedBy(underlines)) ...[a, b],
    }.where((c) => from <= c && c <= to).toList()..sort();
    bool within(List<Stretch> stretches, int at) => stretches.any((s) => s.$1 <= at && at < s.$2);
    for (var i = 0; i + 1 < cuts.length; i++) {
      final a = cuts[i], italic = within(italics, a), line = within(underlines, a);
      // Two letters underlined apart: a little space keeps their lines apart too.
      if (line && a > from && underlines.any((s) => s.$2 == a)) {
        out.add(const TextSpan(text: '\u00A0', style: TextStyle(fontSize: 4)));
      }
      out.add(
        TextSpan(
          text: plain.substring(a, cuts[i + 1]),
          style: !italic && !line
              ? style
              : (style ?? const TextStyle()).copyWith(
                  fontStyle: italic ? FontStyle.italic : null,
                  decoration: line ? TextDecoration.underline : null,
                ),
          recognizer: onTap,
        ),
      );
    }
    return out;
  }

  /// [text] read leniently, as screens need it: a tag it cannot place is dropped, never shown.
  /// (The pipeline refuses such a text, so a built one has none.)
  factory TaggedText.parse(String text) {
    if (!text.contains('<')) return TaggedText(text, const []);
    final plain = StringBuffer();
    final spans = <WordSpan>[];
    final italics = <Stretch>[];
    var pos = 0;
    (WordKind, List<(int, int)>, int)? open;
    int? italic;
    for (final m in _tag.allMatches(text)) {
      plain.write(text.substring(pos, m.start));
      pos = m.end;
      final at = plain.length;
      final name = m[2]!, attr = m[3]!, closing = m[1] == '/', self = m[4] == '/';
      if (name == 'i') {
        if (closing && italic != null && at > italic) {
          // A stretch that matched words cut into parts is one again.
          final joins = italics.isNotEmpty && italics.last.$2 == italic;
          italics.add((joins ? italics.removeLast().$1 : italic, at));
        }
        italic = closing || self ? null : at;
        continue;
      }
      final kind = name == 'w' ? WordKind.match : WordKind.values.byName(name);
      if (closing) {
        if (open != null && open.$1 == kind && at > open.$3) spans.add(WordSpan(kind, open.$2, open.$3, at));
        open = null;
        continue;
      }
      if (open != null) continue;
      final words = name == 'w' ? _words(attr) : const <(int, int)>[];
      if (words == null || (name != 'w' && (attr.isNotEmpty || self))) continue;
      if (self) {
        spans.add(WordSpan(WordKind.untranslated, words, at, at));
      } else {
        open = (kind, words, at);
      }
    }
    plain.write(text.substring(pos));
    return TaggedText(plain.toString(), spans, italics);
  }

  /// The text with [spans] and [italics] written back as tags.
  String get tagged => writeTags(plain, spans, italics);

  /// The Arabic word positions that have a `<w>` tag.
  Set<int> get matched => {
    for (final s in spans)
      if (s.kind == WordKind.match || s.kind == WordKind.untranslated) ...s.positions,
  };
}

List<(int, int)>? _words(String attr) {
  if (attr.length < 5) return null;
  final spec = attr.substring(4, attr.length - 1);
  if (!_spec.hasMatch(spec)) return null;
  final out = <(int, int)>[];
  for (final part in spec.split(',')) {
    final ends = part.split('-');
    final lo = int.parse(ends.first), hi = int.parse(ends.last);
    if (lo < 1 || hi < lo) return null;
    out.add((lo, hi));
  }
  return out;
}

/// The text a reader sees: the translation without its tags.
String stripWordTags(String text) => text.contains('<') ? TaggedText.parse(text).plain : text;

/// [plain] with [spans] and [italics] as tags. Spans must not overlap; an empty match or added stretch is left
/// out. An italic stretch is cut where another tag stands inside it.
String writeTags(String plain, List<WordSpan> spans, [List<Stretch> italics = const []]) {
  final events = <(int, int, String)>[]; // offset, order (close, empty, open; italics inside them), tag
  final cuts = {
    for (final s in spans)
      if (s.end > s.start || s.kind == WordKind.untranslated) ...[s.start, s.end],
  }.toList()..sort();
  for (final (from, to) in italics) {
    var at = from;
    for (final end in [...cuts.where((c) => from < c && c < to), to]) {
      if (end > at) {
        events
          ..add((at, 3, '<i>'))
          ..add((end, -1, '</i>'));
      }
      at = end;
    }
  }
  for (final s in spans) {
    switch (s.kind) {
      case WordKind.untranslated:
        events.add((s.start, 1, '<w n="${s.spec}"/>'));
      case _ when s.end <= s.start:
        break;
      case WordKind.match:
        events
          ..add((s.start, 2, '<w n="${s.spec}">'))
          ..add((s.end, 0, '</w>'));
      case WordKind.added || WordKind.grammar || WordKind.hadhf:
        events
          ..add((s.start, 2, '<${s.kind.name}>'))
          ..add((s.end, 0, '</${s.kind.name}>'));
    }
  }
  events.sort((a, b) => a.$1 != b.$1 ? a.$1 - b.$1 : a.$2 - b.$2);
  final out = StringBuffer();
  var at = 0;
  for (final (offset, _, tag) in events) {
    out
      ..write(plain.substring(at, offset))
      ..write(tag);
    at = offset;
  }
  out.write(plain.substring(at));
  return out.toString();
}

/// The tags of [tagged] carried over to [plain], the same text after the reader edited it.
/// The two are aligned word by word: a stretch keeps its tag over the words that stay, and over
/// the words that replaced its own; words added between stretches are in none; a stretch whose
/// words were all deleted loses its tag.
String carryTags(String tagged, String plain) {
  final old = TaggedText.parse(tagged);
  if (old.spans.isEmpty && old.italics.isEmpty) return plain;
  if (old.plain == plain) return tagged;
  final segs = _align(old.plain, plain);
  int start(int o) {
    for (final g in segs) {
      if (g.os <= o && o < g.oe) return g.same ? g.ns + o - g.os : (o == g.os ? g.ns : g.ne);
    }
    return plain.length;
  }

  int end(int o) {
    for (final g in segs.reversed) {
      if (g.os < o && o <= g.oe) return g.same ? g.ns + o - g.os : (o == g.oe ? g.ne : g.ns);
    }
    return 0;
  }

  // Where a stretch is now, without spaces at its ends.
  Stretch moved(int from, int to) {
    var a = start(from), b = end(to);
    while (a < b && _space.hasMatch(plain[a])) {
      a++;
    }
    while (b > a && _space.hasMatch(plain[b - 1])) {
      b--;
    }
    return (a, b);
  }

  final spans = <WordSpan>[];
  for (final s in old.spans) {
    if (s.kind == WordKind.untranslated) {
      final at = s.start == 0 ? 0 : end(s.start);
      spans.add(s.at(at, at));
      continue;
    }
    final (a, b) = moved(s.start, s.end);
    if (a < b) spans.add(s.at(a, b));
  }
  return writeTags(plain, spans, [
    for (final (from, to) in old.italics)
      if (moved(from, to) case (final a, final b) when a < b) (a, b),
  ]);
}

final RegExp _space = RegExp(r'\s');
final RegExp _token = RegExp(r'[\p{L}\p{M}\p{N}]+|\s+|.', unicode: true, dotAll: true);

/// A stretch of the old text ([os]..[oe]) and what stands in its place in the new ([ns]..[ne]).
typedef _Seg = ({int os, int oe, int ns, int ne, bool same});

/// [a] and [b] cut into the same words (the same), and words that replaced others, paired in order.
List<_Seg> _align(String a, String b) {
  List<(int, int, String)> tokens(String s) => [for (final m in _token.allMatches(s)) (m.start, m.end, m[0]!)];
  final x = tokens(a), y = tokens(b);
  var pre = 0;
  while (pre < x.length && pre < y.length && x[pre].$3 == y[pre].$3) {
    pre++;
  }
  var suf = 0;
  while (suf < x.length - pre && suf < y.length - pre && x[x.length - 1 - suf].$3 == y[y.length - 1 - suf].$3) {
    suf++;
  }
  // The longest common run of words in the middle (none, if the middle is too long to compare).
  final n = x.length - pre - suf, m = y.length - pre - suf;
  final pairs = <(int, int)>[];
  if (n > 0 && m > 0 && n * m <= 4000000) {
    final lcs = List.generate(n + 1, (_) => Int32List(m + 1));
    for (var i = n - 1; i >= 0; i--) {
      for (var j = m - 1; j >= 0; j--) {
        lcs[i][j] = x[pre + i].$3 == y[pre + j].$3
            ? lcs[i + 1][j + 1] + 1
            : (lcs[i + 1][j] > lcs[i][j + 1] ? lcs[i + 1][j] : lcs[i][j + 1]);
      }
    }
    var i = 0, j = 0;
    while (i < n && j < m) {
      if (x[pre + i].$3 == y[pre + j].$3) {
        pairs.add((pre + i++, pre + j++));
      } else if (lcs[i + 1][j] >= lcs[i][j + 1]) {
        i++;
      } else {
        j++;
      }
    }
  }
  final same = [
    for (var k = 0; k < pre; k++) (k, k),
    ...pairs,
    for (var k = suf; k > 0; k--) (x.length - k, y.length - k),
  ];
  final segs = <_Seg>[];
  int oAt(int i) => i < x.length ? x[i].$1 : a.length;
  int nAt(int j) => j < y.length ? y[j].$1 : b.length;
  // The words between two that are the same: paired in order; extra new words join the last pair.
  void between(int i0, int i1, int j0, int j1) {
    final k = i1 - i0, l = j1 - j0;
    if (k == 0) {
      if (l > 0) segs.add((os: oAt(i0), oe: oAt(i0), ns: nAt(j0), ne: nAt(j1), same: false));
      return;
    }
    for (var t = 0; t < k; t++) {
      final ns = t < l ? nAt(j0 + t) : nAt(j1);
      final ne = t >= l ? nAt(j1) : (t == k - 1 ? nAt(j1) : nAt(j0 + t + 1));
      segs.add((os: x[i0 + t].$1, oe: x[i0 + t].$2, ns: ns, ne: ne, same: false));
    }
  }

  var i = 0, j = 0;
  for (final (si, sj) in same) {
    between(i, si, j, sj);
    segs.add((os: x[si].$1, oe: x[si].$2, ns: y[sj].$1, ne: y[sj].$2, same: true));
    i = si + 1;
    j = sj + 1;
  }
  between(i, x.length, j, y.length);
  return segs;
}

/// The word colours, readable as text on the light and the dark paper (4.5:1 at least,
/// test/word_tags_test.dart). The first six are the ones used; the last two only where six
/// cannot keep an ayah's neighbouring words apart ([wordSlots]).
const _light = [
  Color(0xFFB3261E), // red
  Color(0xFF1F5FBF), // blue
  Color(0xFF2E7D32), // green
  Color(0xFF8E24AA), // purple
  Color(0xFFB45309), // amber
  Color(0xFF00796B), // teal
  Color(0xFF6D4C41), // brown
  Color(0xFFAD1457), // pink
];
const _dark = [
  Color(0xFFFF8A80),
  Color(0xFF82B1FF),
  Color(0xFF81C784),
  Color(0xFFCE93D8),
  Color(0xFFFFB74D),
  Color(0xFF4DD0E1),
  Color(0xFFBCAAA4),
  Color(0xFFF48FB1),
];

/// How many colours an ayah's words take turns with.
const wordColourCount = 6;

/// The colours there are, the two spare ones included.
int get wordSlotCount => _light.length;

/// Colour [slot] (from [wordSlots]).
Color slotColour(int slot, Brightness brightness) {
  final list = brightness == Brightness.dark ? _dark : _light;
  return list[slot % list.length];
}

/// The colour of Arabic word [n] where only its own place is known (the Match words screen): six
/// that repeat, so that neighbouring words always differ.
Color wordColour(int n, Brightness brightness) => slotColour((n - 1) % wordColourCount, brightness);

/// The colour slot of each Arabic word matched in [texts], the translations of one ayah. Words that
/// one stretch renders together (`n="1-2"`, a phrase such as al-masjid al-haram) are one group, with
/// one colour, in the Arabic and in every translation. Two groups that are next to each other never
/// share a colour: not in the Arabic, and not in any translation, where two coloured stretches that
/// follow each other are neighbours whatever is between them. A group keeps the colour of its first
/// word ([wordColour]) where that is free, so most keep the colour they have on the Match words
/// screen; else it takes the first free one of the six, then a spare.
///
/// Every translation of the ayah is passed, not just those on screen, so that a word's colour does
/// not change when the reader shows or hides a translation.
Map<int, int> wordSlots(Iterable<TaggedText> texts) {
  // The groups: each word points towards the first word of its group.
  final lead = <int, int>{};
  int find(int n) {
    var r = n;
    while (lead[r] != null && lead[r] != r) {
      r = lead[r]!;
    }
    return r;
  }

  void join(int a, int b) {
    final (x, y) = (find(a), find(b));
    if (x != y) lead[x < y ? y : x] = x < y ? x : y;
  }

  final words = <int>{};
  final coloured = <List<WordSpan>>[];
  for (final t in texts) {
    words.addAll(t.matched);
    final spans = [
      for (final s in t.spans)
        if (s.kind == WordKind.match) s,
    ]..sort((a, b) => a.start.compareTo(b.start));
    for (final s in spans) {
      final ps = s.positions.toList();
      for (final n in ps.skip(1)) {
        join(ps.first, n);
      }
    }
    coloured.add(spans);
  }
  for (final n in words) {
    lead.putIfAbsent(n, () => n);
  }
  final near = <int, Set<int>>{};
  void link(int a, int b) {
    final (x, y) = (find(a), find(b));
    if (x == y) return;
    near.putIfAbsent(x, () => {}).add(y);
    near.putIfAbsent(y, () => {}).add(x);
  }

  for (final spans in coloured) {
    for (var i = 1; i < spans.length; i++) {
      link(spans[i - 1].first!, spans[i].first!);
    }
  }
  for (final n in words) {
    if (words.contains(n + 1)) link(n, n + 1);
  }
  final groupSlot = <int, int>{};
  for (final g in {for (final n in words) find(n)}.toList()..sort()) {
    final taken = {for (final m in near[g] ?? const <int>{}) ?groupSlot[m]};
    var slot = (g - 1) % wordColourCount;
    if (taken.contains(slot)) {
      slot = 0;
      while (taken.contains(slot) && slot < wordSlotCount - 1) {
        slot++;
      }
    }
    groupSlot[g] = slot;
  }
  return {for (final n in words) n: groupSlot[find(n)]!};
}
