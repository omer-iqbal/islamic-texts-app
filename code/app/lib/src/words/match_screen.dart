/// Matching translations to the Arabic words, word by word (code/docs/word-matching.md). The text
/// cannot change here: tap an Arabic word (a long press adds more), then the translation's words
/// that render it, in one translation or several at once. Saved as the same text with its tags,
/// through the edits store.
library;

import 'package:flutter/foundation.dart' show listEquals;
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../edits/label.dart';
import '../edits/overlay.dart';
import '../notes/note_text.dart';
import '../page_bar.dart';
import '../settings.dart';
import '../urdu.dart';
import 'word_tags.dart';

/// What a translation word is matched to: Arabic words, or words English grammar needs or that
/// bring out an understood word (hadhf).
@immutable
class MatchTarget {
  const MatchTarget(this.kind, [this.words = const []]);
  final WordKind kind;
  final List<int> words; // sorted Arabic word positions; empty for added, grammar and hadhf

  static const added = MatchTarget(WordKind.added),
      grammar = MatchTarget(WordKind.grammar),
      hadhf = MatchTarget(WordKind.hadhf);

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

/// A word; its underlined letters (`__z__uhr`) are part of it.
final RegExp _word = RegExp(
  r"(?:[\p{L}\p{M}\p{N}]|__[\p{L}\p{M}]+__)+(?:['’](?:[\p{L}\p{M}]|__[\p{L}\p{M}]+__)+)*",
  unicode: true,
);

/// The matching of one text, apart from the screen: its words, what each is matched to, and the
/// Arabic words left untranslated.
class Matching {
  Matching(String tagged, this.arabicCount) : start = tagged {
    final t = TaggedText.parse(tagged);
    plain = t.plain;
    _italics = t.italics;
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

  /// The print's italics: kept, not matched.
  late final List<Stretch> _italics;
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
    return writeTags(plain, spans, _italics);
  }
}

Widget _wordText(String word, TextStyle style) {
  final t = TaggedText(word, const []).shown;
  return t.underlines.isEmpty
      ? Text(word, style: style)
      : Text.rich(TextSpan(children: t.looks(0, t.plain.length)), style: style);
}

/// Matching translations to the Arabic words of their ayah: one, or several at once ([passages],
/// the same ayah). With several, an Arabic word is chosen once and its words tapped in each
/// translation; the reader picks which translations to show (remembered on this phone).
class MatchScreen extends StatefulWidget {
  MatchScreen({super.key, required this.passages}) : assert(passages.isNotEmpty);
  final List<Passage> passages;

  @override
  State<MatchScreen> createState() => _MatchScreenState();
}

/// The translations last chosen for matching together.
const matchTogetherKey = 'match_together';

class _MatchScreenState extends State<MatchScreen> {
  List<Passage> get _all => widget.passages;
  bool get _several => _all.length > 1;
  Passage get _first => _all.first;
  late final int _arabicCount = _first.arabic!.where((w) => w.$1 > 0).length;
  late final List<Matching> _ms = [for (final p in _all) Matching(p.text, _arabicCount)];
  MatchTarget? _selected;

  /// The editions shown (with several): all, until the reader leaves some out.
  Set<String>? _on;

  @override
  void initState() {
    super.initState();
    if (_several) {
      SharedPreferences.getInstance().then((prefs) {
        final saved = prefs.getStringList(matchTogetherKey);
        if (!mounted || saved == null) return;
        final ids = {for (final p in _all) p.editionId};
        final on = saved.toSet().intersection(ids);
        if (on.isNotEmpty) setState(() => _on = on);
      });
    }
  }

  bool _shown(int k) => _on == null || _on!.contains(_all[k].editionId);

  Future<void> _toggleShown(String id) async {
    final on = {
      ...(_on ?? {for (final p in _all) p.editionId}),
    };
    if (!on.remove(id)) on.add(id);
    if (on.isEmpty) return;
    setState(() => _on = on);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setStringList(matchTogetherKey, on.toList());
  }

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
    final edits = Edits.current;
    var saved = 0;
    for (final (k, p) in _all.indexed) {
      final text = _ms[k].tagged;
      if (text == p.text) continue;
      final waiting = edits.waiting(p.kind, p.editionId, p.surah, p.ayah, p.part);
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
      saved++;
    }
    if (!mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    Navigator.of(context).pop();
    final said = saved == 0
        ? 'Nothing changed'
        : _several
        ? 'Matches saved in $saved translation${saved == 1 ? '' : 's'}'
        : 'Matches saved';
    messenger.showSnackBar(SnackBar(content: Text(said, textDirection: TextDirection.ltr)));
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final brightness = Theme.of(context).brightness;
    final shown = [
      for (var k = 0; k < _all.length; k++)
        if (_shown(k)) k,
    ];
    // Each Arabic word's colour, as the Verse screen gives it: one per phrase matched together.
    final slots = wordSlots([for (final k in shown) TaggedText.parse(_ms[k].tagged)]);
    Color colourOf(int n) => slotColour(slots[n] ?? (n - 1) % wordColourCount, brightness);
    final matched = {for (final k in shown) ..._ms[k].matched};
    final untranslated = shown.isEmpty
        ? const <int>{}
        : shown.map((k) => _ms[k].untranslated).reduce((a, b) => a.intersection(b));
    final sel = _selected;
    Widget chip(String label, String key, VoidCallback? onTap, {bool on = false}) => Padding(
      padding: const EdgeInsets.only(right: 8, bottom: 8),
      child: FilterChip(
        key: ValueKey(key),
        label: Text(label),
        selected: on,
        onSelected: onTap == null ? null : (_) => onTap(),
      ),
    );
    Widget notTranslated(int k, String key) {
      final m = _ms[k];
      return chip(
        'Not translated',
        key,
        sel == null || sel.kind != WordKind.match ? null : () => setState(() => m.toggleUntranslated(sel.words)),
        on: sel != null && sel.kind == WordKind.match && sel.words.every(m.untranslated.contains),
      );
    }

    // One translation's words, each a button that matches it to the chosen Arabic word.
    Widget text(int k) {
      final p = _all[k], m = _ms[k];
      final base = p.urdu
          ? urduStyle(scale: size.englishScale, color: pal.ink)
          : TextStyle(fontSize: (p.rtl ? 18 : 16) * size.englishScale, height: 1.9, color: pal.ink);
      final spans = <InlineSpan>[];
      var at = 0;
      for (final (i, (a, b)) in m.words.indexed) {
        if (a > at) spans.add(TextSpan(text: m.plain.substring(at, a)));
        final t = m.targets[i];
        final style = switch (t?.kind) {
          WordKind.match => TextStyle(color: colourOf(t!.words.first), fontWeight: FontWeight.w600),
          WordKind.grammar => TextStyle(color: pal.ink.withValues(alpha: 0.55), fontStyle: FontStyle.italic),
          // Added with no reason, from before: shown struck through, to be given one.
          WordKind.added => TextStyle(
            color: pal.ink.withValues(alpha: 0.55),
            fontStyle: FontStyle.italic,
            decoration: TextDecoration.lineThrough,
          ),
          WordKind.hadhf => const TextStyle(fontStyle: FontStyle.italic, decoration: TextDecoration.underline),
          _ => const TextStyle(),
        };
        spans.add(
          WidgetSpan(
            alignment: PlaceholderAlignment.baseline,
            baseline: TextBaseline.alphabetic,
            child: GestureDetector(
              key: ValueKey(_several ? 'match_en_${p.editionId}_$i' : 'match_en_$i'),
              behavior: HitTestBehavior.opaque,
              onTap: sel == null ? null : () => setState(() => m.toggle(i, sel)),
              child: Container(
                decoration: t != null && t == sel
                    ? BoxDecoration(color: pal.accent.withValues(alpha: 0.15), borderRadius: BorderRadius.circular(4))
                    : null,
                child: _wordText(m.plain.substring(a, b), base.merge(style)),
              ),
            ),
          ),
        );
        at = b;
      }
      if (at < m.plain.length) spans.add(TextSpan(text: m.plain.substring(at)));
      return Text.rich(
        TextSpan(children: spans),
        key: ValueKey(_several ? 'match_text_${p.editionId}' : 'match_text'),
        textDirection: p.rtl ? TextDirection.rtl : TextDirection.ltr,
        style: base,
      );
    }

    String count(int k) => '${_ms[k].matched.length} of $_arabicCount Arabic words matched';
    final top = [
      Text(
        _several
            ? 'Tap an Arabic word, then its words in each translation. A long press adds another Arabic word.'
            : 'Tap an Arabic word, then its words in the translation. A long press adds another Arabic word.',
        style: Theme.of(context).textTheme.bodySmall,
      ),
      const SizedBox(height: 12),
      Wrap(
        textDirection: TextDirection.rtl,
        spacing: 6,
        runSpacing: 6,
        children: [
          for (final (n, word) in _first.arabic!)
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
                    word,
                    style: TextStyle(
                      fontFamily: _first.arabicFont,
                      fontSize: size.arabicSize,
                      height: 1.7,
                      color: matched.contains(n) ? colourOf(n) : pal.ink,
                      decoration: untranslated.contains(n) ? TextDecoration.lineThrough : null,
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
            'Grammar rule',
            'match_grammar',
            () => setState(() => _selected = sel == MatchTarget.grammar ? null : MatchTarget.grammar),
            on: sel == MatchTarget.grammar,
          ),
          chip(
            'Understood (hadhf)',
            'match_hadhf',
            () => setState(() => _selected = sel == MatchTarget.hadhf ? null : MatchTarget.hadhf),
            on: sel == MatchTarget.hadhf,
          ),
          if (!_several) notTranslated(0, 'match_untranslated'),
        ],
      ),
    ];
    final body = <Widget>[
      if (_several) ...[
        Text('Translations', style: Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent)),
        const SizedBox(height: 4),
        Wrap(
          children: [
            for (final (k, p) in _all.indexed)
              chip(_translator(p), 'match_show_${p.editionId}', () => _toggleShown(p.editionId), on: _shown(k)),
          ],
        ),
        for (final k in shown) ...[
          const Divider(height: 24),
          Row(
            children: [
              Expanded(
                child: Text(
                  _translator(_all[k]),
                  style: Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent),
                ),
              ),
              Text(
                count(k),
                key: ValueKey('match_count_${_all[k].editionId}'),
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
          ),
          const SizedBox(height: 4),
          text(k),
          const SizedBox(height: 4),
          notTranslated(k, 'match_untranslated_${_all[k].editionId}'),
        ],
      ] else ...[
        const Divider(height: 24),
        text(0),
        const SizedBox(height: 16),
        Text(count(0), key: const ValueKey('match_count'), style: Theme.of(context).textTheme.bodySmall),
      ],
      const SizedBox(height: 12),
      FilledButton(key: const ValueKey('match_save'), onPressed: _save, child: const Text('Save')),
    ];
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Scaffold(
        appBar: PageBar(
          title: Text(
            _several ? '${_first.surah}:${_first.ayah} · Match words' : '${_first.title} · Match words',
            overflow: TextOverflow.ellipsis,
          ),
        ),
        body: _several
            // The Arabic stays in view above the translations.
            ? Column(
                children: [
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: top),
                  ),
                  const Divider(height: 1),
                  Expanded(
                    child: ListView(
                      key: const ValueKey('match'),
                      padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
                      children: body,
                    ),
                  ),
                ],
              )
            : ListView(
                key: const ValueKey('match'),
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
                children: [...top, ...body],
              ),
      ),
    );
  }

  /// The translator's name: the passage title after "surah:ayah · ".
  String _translator(Passage p) {
    final at = p.title.indexOf(' · ');
    return at < 0 ? p.title : p.title.substring(at + 3);
  }
}
