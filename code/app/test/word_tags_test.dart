import 'dart:math';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/words/match_screen.dart';
import 'package:mushaf_study/src/words/word_tags.dart';

void main() {
  matchingTests();
  const text =
      '<w n="1">Thee</w> <w n="2">do we worship</w>,[^21] <w n="3,5">and Thine</w> '
      '<added>is</added> <hadhf>I begin</hadhf><w n="4"/> <w n="6-7">aid</w>.';

  test('read as code/pipeline/word_tags.py reads it: the same text and offsets', () {
    final t = TaggedText.parse(text);
    expect(t.plain, 'Thee do we worship,[^21] and Thine is I begin aid.');
    expect(t.spans, [
      const WordSpan(WordKind.match, [(1, 1)], 0, 4),
      const WordSpan(WordKind.match, [(2, 2)], 5, 18),
      const WordSpan(WordKind.match, [(3, 3), (5, 5)], 25, 34),
      const WordSpan(WordKind.added, [], 35, 37),
      const WordSpan(WordKind.hadhf, [], 38, 45),
      const WordSpan(WordKind.untranslated, [(4, 4)], 45, 45),
      const WordSpan(WordKind.match, [(6, 7)], 46, 49),
    ]);
    expect(t.matched, {1, 2, 3, 4, 5, 6, 7});
    expect(t.tagged, text, reason: 'written back as it was');
    expect(stripWordTags(text), t.plain);
    expect(stripWordTags('No tags, a note[^2].'), 'No tags, a note[^2].');
  });

  test('a tag that cannot be placed is dropped, never shown', () {
    expect(stripWordTags('<w n="1">a <w n="2">b</w></w> <w>c</w> <added n="1">d</added>'), 'a b c d');
    expect(TaggedText.parse('<w n="0">x</w> <w n="3-2">y</w>').spans, isEmpty);
  });

  group('letters underlined in the print', () {
    test('are read by the reader without the lines around them, and stay in the text', () {
      const text = 'Pay <w n="1"><i>__z__uhr</i></w>,[^2] <w n="2">a__dh__an</w> __d____h__.';
      final t = TaggedText.parse(text), shown = t.shown;
      expect(t.plain, 'Pay __z__uhr,[^2] a__dh__an __d____h__.');
      expect(t.underlines, isEmpty);
      expect(t.tagged, text);
      expect(shown.plain, 'Pay zuhr,[^2] adhan dh.');
      expect(shown.underlines, [(4, 5), (15, 17), (20, 21), (21, 22)]);
      expect(shown.italics, [(4, 8)]);
      expect([for (final s in shown.spans) (s.start, s.end)], [(4, 8), (14, 19)]);
      String look(InlineSpan s) => [
        (s as TextSpan).text,
        if (s.style?.fontStyle == FontStyle.italic) 'i',
        if (s.style?.decoration == TextDecoration.underline) 'u',
      ].join('/');
      expect([for (final s in shown.looks(0, 9)) look(s)], ['Pay ', 'z/i/u', 'uhr/i', ',']);
      expect([for (final s in shown.looks(20, 23)) look(s)], ['d/u', '\u00A0', 'h/u', '.'], reason: 'two lines, apart');
    });

    test('lines that are no underlining stay: a dash, a blank, a line with spaces', () {
      for (final s in ['and __ so__', 'one__two', '__ a __', '____', '__a b__', '_z_']) {
        expect(TaggedText.parse(s).shown.plain, s);
      }
    });

    test('are part of their word when it is matched', () {
      final m = Matching('at __z__uhr, a__dh__an', 3)..toggle(1, const MatchTarget(WordKind.match, [2]));
      expect([for (final (a, b) in m.words) m.plain.substring(a, b)], ['at', '__z__uhr', 'a__dh__an']);
      expect(m.tagged, 'at <w n="2">__z__uhr</w>, a__dh__an');
      expect(carryTags('at <w n="2">zuhr</w>, all', 'at __z__uhr, all'), 'at <w n="2">__z__uhr</w>, all');
    });
  });

  group('italics', () {
    const text = 'Pay <w n="1"><i>one</i></w><i> </i><w n="2"><i>two</i> three</w>, <i>four</i>.';
    test('are read apart from the matching, whole, and written back in parts', () {
      final t = TaggedText.parse(text);
      expect(t.plain, 'Pay one two three, four.');
      expect(t.spans.map((s) => (s.start, s.end)), [(4, 7), (8, 17)]);
      expect(t.italics, [(4, 11), (19, 23)]);
      expect(t.tagged, text);
      expect(TaggedText.parse('<i>one</i> two').tagged, '<i>one</i> two');
      expect(
        writeTags(
          'one two',
          const [
            WordSpan(WordKind.untranslated, [(1, 1)], 3, 3),
          ],
          const [(0, 7)],
        ),
        '<i>one</i><w n="1"/><i> two</i>',
      );
    });
    test('stay when the text is edited, with or without matched words', () {
      expect(carryTags('Pay the <i>zakat</i> now', 'Pay your zakat today'), 'Pay your <i>zakat</i> today');
      expect(carryTags('Pay the <i>zakat</i>.', 'Pay the alms.'), 'Pay the <i>alms</i>.');
      expect(carryTags('Pay the <i>zakat</i>.', 'Pay.'), 'Pay.');
      expect(carryTags(text, 'Pay one two three, five.'), text.replaceAll('four', 'five'));
    });
    test('stay when words are matched', () {
      final m = Matching('Pay the <i>zakat duly</i>', 2)..toggle(2, const MatchTarget(WordKind.match, [2]));
      expect(m.tagged, 'Pay the <w n="2"><i>zakat</i></w><i> duly</i>');
      m.toggle(2, const MatchTarget(WordKind.match, [2]));
      expect(m.tagged, 'Pay the <i>zakat duly</i>');
    });
  });

  group('an edit keeps the tags of the words it leaves', () {
    const before = '<w n="1">In the name</w> <w n="2">of God</w>, <w n="3">the Merciful</w>.';
    test('a word corrected inside a stretch', () {
      expect(
        carryTags(before, 'In the name of Allah, the Merciful.'),
        '<w n="1">In the name</w> <w n="2">of Allah</w>, <w n="3">the Merciful</w>.',
      );
    });
    test('text added before and after', () {
      expect(
        carryTags(before, '(1) In the name of God, the Merciful. (end)'),
        '(1) <w n="1">In the name</w> <w n="2">of God</w>, <w n="3">the Merciful</w>. (end)',
      );
    });
    test('an edit across two stretches keeps what is left of each', () {
      expect(
        carryTags(before, 'In the nam God, the Merciful.'),
        '<w n="1">In the nam</w> <w n="2">God</w>, <w n="3">the Merciful</w>.',
      );
    });
    test('a stretch whose words were replaced keeps its tag over the new words', () {
      expect(
        carryTags(before, 'In the name of God, X.'),
        '<w n="1">In the name</w> <w n="2">of God</w>, <w n="3">X</w>.',
      );
    });
    test('a stretch whose words were all deleted loses its tag', () {
      expect(carryTags(before, 'In the name of God.'), '<w n="1">In the name</w> <w n="2">of God</w>.');
    });
    test('words added between stretches are in none', () {
      expect(
        carryTags(before, 'In the name of God, Most High, the Merciful.'),
        '<w n="1">In the name</w> <w n="2">of God</w>, Most High, <w n="3">the Merciful</w>.',
      );
    });
    test('an untranslated word stays', () {
      expect(carryTags('<w n="1">Say</w><w n="2"/>: he', 'Say: she'), '<w n="1">Say</w><w n="2"/>: she');
    });
    test('unchanged text and text without tags pass through', () {
      expect(carryTags(before, stripWordTags(before)), before);
      expect(carryTags('Plain.', 'Plain!'), 'Plain!');
    });
  });

  test('neighbouring words never share a colour, in either theme', () {
    for (final b in Brightness.values) {
      for (var n = 1; n < 12; n++) {
        expect(wordColour(n, b), isNot(wordColour(n + 1, b)));
      }
    }
  });

  test('every word colour is readable as text on its paper (4.5:1), and all differ', () {
    double contrast(Color a, Color b) {
      final (x, y) = (a.computeLuminance(), b.computeLuminance());
      return (max(x, y) + 0.05) / (min(x, y) + 0.05);
    }

    for (final (b, paper) in [(Brightness.light, Palette.light.paper), (Brightness.dark, Palette.dark.paper)]) {
      final colours = [for (var s = 0; s < wordSlotCount; s++) slotColour(s, b)];
      expect(colours.toSet(), hasLength(wordSlotCount));
      for (final c in colours) {
        expect(contrast(c, paper), greaterThanOrEqualTo(4.5), reason: '$c on $paper');
      }
    }
  });

  group('wordSlots', () {
    // Colour slots must differ wherever two words are next to each other.
    void apart(Map<int, int> slots, int a, int b) => expect(slots[a], isNot(slots[b]), reason: 'words $a and $b');

    test('a word keeps its own colour where that is free', () {
      final slots = wordSlots([TaggedText.parse('<w n="1">a</w> <w n="2">b</w> <w n="3">c</w>')]);
      expect(slots, {1: 0, 2: 1, 3: 2});
    });

    test('words 1 and 7 share a colour unless a translation puts them side by side', () {
      final words = [for (var n = 1; n <= 7; n++) '<w n="$n">w$n</w>'];
      expect(wordSlots([TaggedText.parse(words.join(' '))])[7], 0, reason: 'far apart: the colour repeats');
      final apartIn = TaggedText.parse([...words.sublist(1, 6), words[6], words[0]].join(' '));
      final slots = wordSlots([TaggedText.parse(words.join(' ')), apartIn]);
      apart(slots, 7, 1);
      apart(slots, 7, 6);
      for (var n = 1; n < 7; n++) {
        apart(slots, n, n + 1);
      }
    });

    test('neighbours apart in every translation at once, with words in any order', () {
      final texts = [
        TaggedText.parse('<w n="1">a</w> <w n="7">b</w> <grammar>x</grammar> <w n="2">c</w> <w n="8">d</w>'),
        TaggedText.parse('<w n="8">a</w> <w n="1">b</w> <w n="4">c</w> <w n="7">d</w> <w n="5"/>'),
        TaggedText.parse('<w n="6">a</w> <w n="2">b</w> <w n="9">c</w> <w n="3">d</w>'),
      ];
      final slots = wordSlots(texts);
      expect(slots.keys.toSet(), {1, 2, 3, 4, 5, 6, 7, 8, 9});
      for (final t in texts) {
        final firsts = [
          for (final s in t.spans)
            if (s.kind == WordKind.match) s.first!,
        ];
        for (var i = 1; i < firsts.length; i++) {
          apart(slots, firsts[i - 1], firsts[i]);
        }
      }
      for (var n = 1; n < 9; n++) {
        apart(slots, n, n + 1);
      }
      expect(slots.values.every((s) => s < wordColourCount), isTrue, reason: 'six were enough');
    });

    test('words matched together as one phrase take one colour, in the Arabic and everywhere', () {
      // A phrase of two words (n="2-3") in one translation; another renders them apart, side by side.
      final texts = [
        TaggedText.parse('<w n="1">a</w> <w n="2-3">the sacred mosque</w> <w n="4">b</w>'),
        TaggedText.parse('<w n="1">a</w> <w n="2">mosque</w> <w n="3">sacred</w> <w n="4">b</w>'),
        TaggedText.parse('<w n="4">b</w> <w n="2,5">c</w> <grammar>d</grammar>'),
      ];
      final slots = wordSlots(texts);
      expect(slots[2], slots[3], reason: 'one phrase');
      expect(slots[5], slots[2], reason: 'n="2,5" joins 5 to the phrase too');
      apart(slots, 1, 2);
      apart(slots, 3, 4);
      expect(slots[2], 1, reason: 'the colour of the phrase\'s first word');
    });

    test('a translation that one word fills, or none, gives nothing to keep apart', () {
      expect(wordSlots([TaggedText.parse('<w n="1">a</w> and <w n="1">b</w>')]), {1: 0});
      expect(wordSlots([TaggedText.parse('no tags')]), isEmpty);
    });
  });
}

void matchingTests() {
  group('Matching', () {
    test('words are the text\'s words, not the numbers of its note markers', () {
      final m = Matching('Thee do we worship,[^21] and Thine.', 4);
      expect([for (final (a, b) in m.words) m.plain.substring(a, b)], ['Thee', 'do', 'we', 'worship', 'and', 'Thine']);
      expect(m.tagged, 'Thee do we worship,[^21] and Thine.');
    });

    test('neighbouring words matched alike make one stretch; others their own', () {
      final m = Matching('Thee do we worship,[^21] and Thine.', 4);
      const w1 = MatchTarget(WordKind.match, [1]), w2 = MatchTarget(WordKind.match, [2]);
      const w34 = MatchTarget(WordKind.match, [3, 4]);
      m
        ..toggle(0, w1)
        ..toggle(1, w2)
        ..toggle(2, w2)
        ..toggle(3, w2)
        ..toggle(4, MatchTarget.grammar)
        ..toggle(5, w34);
      expect(
        m.tagged,
        '<w n="1">Thee</w> <w n="2">do we worship</w>,[^21] <grammar>and</grammar> <w n="3-4">Thine</w>.',
      );
      expect(m.matched, {1, 2, 3, 4});
      m.toggle(5, w34);
      expect(m.tagged, '<w n="1">Thee</w> <w n="2">do we worship</w>,[^21] <grammar>and</grammar> Thine.');
    });

    test('an untranslated word follows the stretch of the word before it, and frees its English', () {
      final m = Matching('<w n="1">Say</w> <w n="2">he</w> is', 3);
      expect(m.targets, [
        const MatchTarget(WordKind.match, [1]),
        const MatchTarget(WordKind.match, [2]),
        null,
      ]);
      m.toggleUntranslated([2]);
      expect(m.tagged, '<w n="1">Say</w><w n="2"/> he is');
      m.toggleUntranslated([2]);
      expect(m.tagged, '<w n="1">Say</w> he is');
    });

    test('a text read and written back unchanged is the same text', () {
      const text = '<w n="1">Thee</w> <w n="2,4">do we</w> <hadhf>worship</hadhf><w n="3"/>.';
      expect(Matching(text, 4).tagged, text);
      final m = Matching(text, 4)..toggle(3, const MatchTarget(WordKind.match, [2, 4]));
      expect(m.tagged, '<w n="1">Thee</w> <w n="2,4">do we worship</w><w n="3"/>.', reason: 'never inside a stretch');
      final n = Matching('<w n="1">a</w><w n="3"/> <w n="2">b</w>', 3)
        ..toggle(1, const MatchTarget(WordKind.match, [1]));
      expect(n.tagged, '<w n="1">a b</w><w n="3"/>', reason: 'an untranslated tag never ends up inside a stretch');
    });
  });
}
