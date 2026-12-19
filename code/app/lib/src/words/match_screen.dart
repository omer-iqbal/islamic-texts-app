/// Matching a translation to the Arabic words, word by word (code/docs/word-matching.md). The text
/// cannot change here: tap an Arabic word (a long press adds more), then the translation's words
/// that render it. Saved as the same text with its tags, through the edits store.
library;

import 'package:flutter/foundation.dart' show listEquals;
import 'package:material_ui/material_ui.dart';

import '../edits/label.dart';
import '../edits/overlay.dart';
import '../notes/note_text.dart';
import '../settings.dart';
import '../urdu.dart';
import 'word_tags.dart';

/// What a translation word is matched to: Arabic words, or words added or brought out in English.
@immutable
class MatchTarget {
  const MatchTarget(this.kind, [this.words = const []]);
  final WordKind kind;
  final List<int> words; // sorted Arabic word positions; empty for added and hadhf

  static const added = MatchTarget(WordKind.added), hadhf = MatchTarget(WordKind.hadhf);

  /// The (first, last) ranges of [words].
  List<(int, int)> get ranges {
    final out = <(int, int)>[];
    for (final n in words) {
      if (out.isNotEmpty && out.last.$2 == n - 1) {
        out.last = (out.last.$1, n);
      } else {
        out.add((n, n));
      }
    }
    return out;
  }

  @override
  bool operator ==(Object other) => other is MatchTarget && other.kind == kind && listEquals(other.words, words);

  @override
  int get hashCode => Object.hash(kind, Object.hashAll(words));
}

final RegExp _word = RegExp(r"[\p{L}\p{M}\p{N}]+(?:['’][\p{L}\p{M}]+)*", unicode: true);

/// The matching of one text, apart from the screen: its words, what each is matched to, and the
/// Arabic words left untranslated.
class Matching {
  Matching(String tagged, this.arabicCount) : start = tagged {
    final t = TaggedText.parse(tagged);
    plain = t.plain;
    final markers = [for (final m in noteMarker.allMatches(plain)) (m.start, m.end)];
    words = [
      for (final m in _word.allMatches(plain))
        if (!markers.any((r) => r.$1 <= m.start && m.end <= r.$2)) (m.start, m.end),
    ];
    targets = [
      for (final (a, b) in words)
        () {
          for (final s in t.spans) {
            if (s.kind != WordKind.untranslated && s.start <= a && b <= s.end) {
              return MatchTarget(s.kind, s.kind == WordKind.match ? (s.positions.toSet().toList()..sort()) : const []);
            }
          }
          return null;
        }(),
    ];
    for (final s in t.spans) {
      if (s.kind == WordKind.untranslated) {
        for (final n in s.positions) {
          _wasAt[n] = s.start;
        }
      }
    }
    untranslated = {..._wasAt.keys};
  }

  final String start;
  final int arabicCount;
  late final String plain;
  late final List<(int, int)> words;
  late final List<MatchTarget?> targets;
  late final Set<int> untranslated;

  /// Where each untranslated word's tag was in the text as loaded: it stays there.
  final Map<int, int> _wasAt = {};

  /// Matches word [i] to [to], or unmatches it if it already was.
  void toggle(int i, MatchTarget to) {
    targets[i] = targets[i] == to ? null : to;
    if (to.kind == WordKind.match) untranslated.removeAll(to.words);
  }

  /// Marks the Arabic [words] as untranslated, or not any more; their English words are unmatched.
  void toggleUntranslated(List<int> words) {
    if (words.every(untranslated.contains)) {
      untranslated.removeAll(words);
      return;
    }
    untranslated.addAll(words);
    for (var i = 0; i < targets.length; i++) {
      if (targets[i]?.words.any(words.contains) ?? false) targets[i] = null;
    }
  }

  /// The Arabic words matched to something, or marked untranslated.
  Set<int> get matched => {...untranslated, for (final t in targets) ...?t?.words};

  /// The text with its tags: neighbouring words matched alike make one stretch.
  String get tagged {
    final spans = <WordSpan>[];
    for (var i = 0; i < words.length; i++) {
      final t = targets[i];
      if (t == null) continue;
      var j = i;
      while (j + 1 < words.length && targets[j + 1] == t) {
        j++;
      }
      spans.add(WordSpan(t.kind, t.ranges, words[i].$1, words[j].$2));
      i = j;
    }
    for (final n in untranslated.toList()..sort()) {
      // Where it was; else after the stretches of the Arabic words before it, at the start if none.
      var at = 0;
      for (final s in spans) {
        if (s.kind == WordKind.match && s.first! < n && s.end > at) at = s.end;
      }
      final was = _wasAt[n];
      if (was != null && !spans.any((s) => s.start < was && was < s.end)) at = was; // never inside a stretch
      spans.add(WordSpan(WordKind.untranslated, [(n, n)], at, at));
    }
    spans.sort((a, b) => a.start - b.start);
    return writeTags(plain, spans);
  }
}

class MatchScreen extends StatefulWidget {
  const MatchScreen({super.key, required this.passage});
  final Passage passage;

  @override
  State<MatchScreen> createState() => _MatchScreenState();
}

class _MatchScreenState extends State<MatchScreen> {
  Passage get p => widget.passage;
  late final Matching _m = Matching(p.text, p.arabic!.where((w) => w.$1 > 0).length);
  MatchTarget? _selected;

  void _tapArabic(int n, {bool add = false}) => setState(() {
    final s = _selected;
    if (add && s != null && s.kind == WordKind.match) {
      final words = {...s.words};
      if (!words.remove(n)) words.add(n);
      _selected = words.isEmpty ? null : MatchTarget(WordKind.match, words.toList()..sort());
    } else {
      _selected = s == MatchTarget(WordKind.match, [n]) ? null : MatchTarget(WordKind.match, [n]);
    }
  });

  Future<void> _save() async {
    final text = _m.tagged;
    final edits = Edits.current;
    final waiting = edits.waiting(p.kind, p.editionId, p.surah, p.ayah, p.part);
    if (text != p.text) {
      // Matching changes no word, so a verification waiting to be sent still holds.
      await edits.save(
        p.kind,
        p.editionId,
        p.surah,
        p.ayah,
        part: p.part,
        base: p.text,
        text: text,
        verified: waiting?.verified ?? false,
        print: waiting?.verified ?? false ? waiting!.print : null,
      );
    }
    if (!mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    Navigator.of(context).pop();
    messenger.showSnackBar(
      SnackBar(content: Text(text == p.text ? 'Nothing changed' : 'Matches saved', textDirection: TextDirection.ltr)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final brightness = Theme.of(context).brightness;
    final matched = _m.matched;
    final sel = _selected;
    Color colourOf(int n) => wordColour(n, brightness);
    Widget chip(String label, String key, VoidCallback? onTap, {bool on = false}) => Padding(
      padding: const EdgeInsets.only(right: 8, bottom: 8),
      child: FilterChip(
        key: ValueKey(key),
        label: Text(label),
        selected: on,
        onSelected: onTap == null ? null : (_) => onTap(),
      ),
    );
    final base = p.urdu
        ? urduStyle(scale: size.englishScale, color: pal.ink)
        : TextStyle(fontSize: (p.rtl ? 18 : 16) * size.englishScale, height: 1.9, color: pal.ink);
    final spans = <InlineSpan>[];
    var at = 0;
    for (final (i, (a, b)) in _m.words.indexed) {
      if (a > at) spans.add(TextSpan(text: _m.plain.substring(at, a)));
      final t = _m.targets[i];
      final style = switch (t?.kind) {
        WordKind.match => TextStyle(color: colourOf(t!.words.first), fontWeight: FontWeight.w600),
        WordKind.added => TextStyle(color: pal.ink.withValues(alpha: 0.55), fontStyle: FontStyle.italic),
        WordKind.hadhf => TextStyle(fontStyle: FontStyle.italic, decoration: TextDecoration.underline),
        _ => const TextStyle(),
      };
      spans.add(
        WidgetSpan(
          alignment: PlaceholderAlignment.baseline,
          baseline: TextBaseline.alphabetic,
          child: GestureDetector(
            key: ValueKey('match_en_$i'),
            behavior: HitTestBehavior.opaque,
            onTap: sel == null ? null : () => setState(() => _m.toggle(i, sel)),
            child: Container(
              decoration: t != null && t == sel
                  ? BoxDecoration(color: pal.accent.withValues(alpha: 0.15), borderRadius: BorderRadius.circular(4))
                  : null,
              child: Text(_m.plain.substring(a, b), style: base.merge(style)),
            ),
          ),
        ),
      );
      at = b;
    }
    if (at < _m.plain.length) spans.add(TextSpan(text: _m.plain.substring(at)));
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Scaffold(
        appBar: AppBar(title: Text('${p.title} · Match words', overflow: TextOverflow.ellipsis)),
        body: ListView(
          key: const ValueKey('match'),
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
          children: [
            Text(
              'Tap an Arabic word, then its words in the translation. A long press adds another Arabic word.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 12),
            Wrap(
              textDirection: TextDirection.rtl,
              spacing: 6,
              runSpacing: 6,
              children: [
                for (final (n, text) in p.arabic!)
                  if (n > 0)
                    InkWell(
                      key: ValueKey('match_ar_$n'),
                      borderRadius: BorderRadius.circular(6),
                      onTap: () => _tapArabic(n),
                      onLongPress: () => _tapArabic(n, add: true),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 4),
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(6),
                          border: Border.all(
                            color: sel != null && sel.words.contains(n) ? pal.accent : Colors.transparent,
                            width: 2,
                          ),
                        ),
                        child: Text(
                          text,
                          style: TextStyle(
                            fontFamily: p.arabicFont,
                            fontSize: size.arabicSize,
                            height: 1.7,
                            color: matched.contains(n) ? colourOf(n) : pal.ink,
                            decoration: _m.untranslated.contains(n) ? TextDecoration.lineThrough : null,
                          ),
                        ),
                      ),
                    ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              children: [
                chip(
                  'Added in English',
                  'match_added',
                  () => setState(() => _selected = MatchTarget.added),
                  on: sel == MatchTarget.added,
                ),
                chip(
                  'Understood (hadhf)',
                  'match_hadhf',
                  () => setState(() => _selected = MatchTarget.hadhf),
                  on: sel == MatchTarget.hadhf,
                ),
                chip(
                  'Not translated',
                  'match_untranslated',
                  sel == null || sel.kind != WordKind.match
                      ? null
                      : () => setState(() => _m.toggleUntranslated(sel.words)),
                  on: sel != null && sel.kind == WordKind.match && sel.words.every(_m.untranslated.contains),
                ),
              ],
            ),
            const Divider(height: 24),
            Text.rich(
              TextSpan(children: spans),
              key: const ValueKey('match_text'),
              textDirection: p.rtl ? TextDirection.rtl : TextDirection.ltr,
              style: base,
            ),
            const SizedBox(height: 16),
            Text(
              '${matched.length} of ${_m.arabicCount} Arabic words matched',
              key: const ValueKey('match_count'),
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 12),
            FilledButton(key: const ValueKey('match_save'), onPressed: _save, child: const Text('Save')),
          ],
        ),
      ),
    );
  }
}
