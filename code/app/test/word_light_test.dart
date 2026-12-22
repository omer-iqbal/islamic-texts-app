import 'package:flutter/gestures.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/edits/overlay.dart';
import 'package:mushaf_study/src/notes/note_text.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/urdu.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:mushaf_study/src/words/word_tags.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

/// The Verse screen's word colours in every translation, Urdu too, and a tap on a translation's
/// matched words that lights up their Arabic (code/docs/word-matching.md).
void main() {
  late Database db;
  late Settings settings;
  late Content content;

  // The test database (notes_test), with an Urdu translation; 2:1 has two Arabic words. The
  // translations' words are made up, in Latin letters.
  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    db = await notes.makeDb();
    await db.insert('edition', {'edition_id': 'ur.c', 'kind': 'translation', 'language': 'ur', 'direction': 'rtl'});
    await db.insert('edition_name', {'edition_id': 'ur.c', 'language': 'en', 'name': 'Urdu', 'author': 'Author C'});
    await db.insert('quran_translation_text', {
      'edition_id': 'ur.c',
      'surah_no': 2,
      'ayah_no': 1,
      'text': '<w n="2">kitab</w> <w n="1">yeh</w>',
    });
    await db.update('quran_translation_text', {
      'text': '<w n="1">that</w> <added>is</added> <w n="2">book</w>',
    }, where: "edition_id = 'en.b' AND surah_no = 2");
    content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs);
    settings.verseTranslations = ['en.b', 'ur.c'];
  });
  tearDown(() async {
    Edits.current = Edits.none;
    await db.close();
  });

  Future<void> pump(WidgetTester tester) async {
    tester.view.physicalSize = const Size(500, 1400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          home: VerseScreen(content: content, surah: 2, ayah: 1),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  /// The styles of the stretches of translation [id], by their text.
  Map<String, TextStyle?> styles(WidgetTester tester, String id) {
    final out = <String, TextStyle?>{};
    final text = tester.widget<RichText>(
      find.descendant(of: find.byKey(ValueKey('vt_$id')), matching: find.byType(RichText)).first,
    );
    text.text.visitChildren((s) {
      if (s is TextSpan && s.text != null) out[s.text!] = s.style;
      return true;
    });
    return out;
  }

  TextSpan span(WidgetTester tester, String id, String words) {
    late TextSpan found;
    tester
        .widget<RichText>(find.descendant(of: find.byKey(ValueKey('vt_$id')), matching: find.byType(RichText)).first)
        .text
        .visitChildren((s) {
          if (s is TextSpan && s.text == words) found = s;
          return true;
        });
    return found;
  }

  testWidgets('with the setting, the Urdu is coloured too, in Nastaliq, each word as in the English', (tester) async {
    settings.colourWords = true;
    await pump(tester);
    final en = styles(tester, 'en.b'), ur = styles(tester, 'ur.c');
    const light = Brightness.light;
    expect(en['that']?.color, wordColour(1, light));
    expect(en['book']?.color, wordColour(2, light));
    expect(en[' is ']?.color, isNull, reason: 'an added word is not coloured');
    expect(ur['yeh']?.color, en['that']?.color, reason: 'the same Arabic word, the same colour');
    expect(ur['kitab']?.color, en['book']?.color);
    final urdu = tester.widget<RichText>(
      find.descendant(of: find.byKey(const ValueKey('vt_ur.c')), matching: find.byType(RichText)).first,
    );
    expect(urdu.text.style?.fontFamily, nastaliqFamily);
    expect(urdu.textDirection, TextDirection.rtl);
    expect(find.textContaining('<'), findsNothing);
  });

  testWidgets('a tap on a translation\'s matched words lights up their Arabic and the same words elsewhere', (
    tester,
  ) async {
    settings.colourWords = true;
    await pump(tester);
    expect(find.byKey(const ValueKey('vw_lit_2:1:2')), findsNothing);
    (span(tester, 'en.b', 'book').recognizer! as TapGestureRecognizer).onTap!();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('vw_lit_2:1:2')), findsOneWidget);
    expect(find.byKey(const ValueKey('vw_lit_2:1:1')), findsNothing);
    final lit = litBand(wordColour(2, Brightness.light), Palette.light.paper);
    expect(styles(tester, 'en.b')['book']?.backgroundColor, lit);
    expect(styles(tester, 'ur.c')['kitab']?.backgroundColor, lit, reason: 'the Urdu for the same word');
    expect(styles(tester, 'en.b')['that']?.backgroundColor, isNull);

    // Another word moves the light; the same one again turns it off.
    (span(tester, 'ur.c', 'yeh').recognizer! as TapGestureRecognizer).onTap!();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('vw_lit_2:1:1')), findsOneWidget);
    expect(find.byKey(const ValueKey('vw_lit_2:1:2')), findsNothing);
    (span(tester, 'ur.c', 'yeh').recognizer! as TapGestureRecognizer).onTap!();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('vw_lit_2:1:1')), findsNothing);
    expect(styles(tester, 'en.b')['that']?.backgroundColor, isNull);
  });

  testWidgets('a real tap on the words works, and without the colours the light is the accent', (tester) async {
    await pump(tester);
    expect(styles(tester, 'en.b')['book']?.color, isNull, reason: 'the setting is off');
    await tester.tapOnText(find.textRange.ofSubstring('book'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('vw_lit_2:1:2')), findsOneWidget);
    expect(styles(tester, 'en.b')['book']?.backgroundColor, litBand(Palette.light.accent, Palette.light.paper));
  });

  testWidgets('an Arabic word is lit up by a tap on its translation, and its own tap stays for its word page', (
    tester,
  ) async {
    await pump(tester);
    await tester.tapOnText(find.textRange.ofSubstring('that'));
    await tester.pumpAndSettle();
    final word = find.byKey(const ValueKey('vw_2:1:1'));
    expect(find.descendant(of: word, matching: find.byKey(const ValueKey('vw_lit_2:1:1'))), findsOneWidget);
    expect(tester.widget<InkWell>(word).onTap, isNotNull);
  });
}
