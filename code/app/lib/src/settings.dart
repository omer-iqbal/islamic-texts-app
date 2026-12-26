import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app.dart';
import 'content.dart';
import 'contextual/contextual_settings.dart';
import 'contextual/divisions.dart';
import 'dictionary_order.dart';
import 'edits/overlay.dart';
import 'edits/verifier.dart';
import 'hadith_shown.dart';
import 'mushaf_choice/chooser.dart';
import 'mushaf_choice/edition.dart';
import 'notes/editions.dart';
import 'notes/translation_choice.dart';
import 'words/progress.dart';

/// The reader's settings (plan section 9.1): theme and two text sizes,
/// kept in shared preferences. Screens read them with [Settings.of], so a
/// change redraws whatever shows that text.
class Settings extends ChangeNotifier {
  Settings._(this._prefs);
  final SharedPreferences _prefs;

  static Future<Settings> load() async => Settings._(await SharedPreferences.getInstance());

  static Settings of(BuildContext context) => context.dependOnInheritedWidgetOfExactType<SettingsScope>()!.notifier!;

  ThemeMode get themeMode => ThemeMode.values.asNameMap()[_prefs.getString('theme')] ?? ThemeMode.system;
  set themeMode(ThemeMode m) {
    _prefs.setString('theme', m.name);
    notifyListeners();
  }

  /// Arabic text on the Verse and Word screens, in points of the verse text.
  static const arabicMin = 20.0, arabicMax = 48.0, arabicDefault = 30.0;
  double get arabicSize => _prefs.getDouble('arabic_size') ?? arabicDefault;
  set arabicSize(double v) {
    _prefs.setDouble('arabic_size', v);
    notifyListeners();
  }

  /// English text (translations and Lane), in points of the translation.
  static const englishMin = 12.0, englishMax = 26.0, englishDefault = 16.0;
  double get englishSize => _prefs.getDouble('english_size') ?? englishDefault;
  set englishSize(double v) {
    _prefs.setDouble('english_size', v);
    notifyListeners();
  }

  /// The mushaf the reader chose on first launch; null until then. Content
  /// reads the same 'mushaf' preference (Content.edition).
  MushafEdition? get mushafChoice => MushafEdition.fromName(_prefs.getString('mushaf'));
  MushafEdition get mushaf => mushafChoice ?? MushafEdition.madinah;
  set mushaf(MushafEdition e) {
    _prefs.setString('mushaf', e.name);
    notifyListeners();
  }

  /// Which view the Quran opens in: the mushaf's pages or the Contextual reading view.
  ReadingView get readingView => ReadingView.values.asNameMap()[_prefs.getString('reading_view')] ?? ReadingView.page;
  set readingView(ReadingView v) {
    _prefs.setString('reading_view', v.name);
    notifyListeners();
  }

  /// Translation ids shown under each ayah in the Contextual view, in order; may be empty.
  List<String> get contextTranslations =>
      keptTranslations(_prefs.getStringList('context_translations') ?? const ['en.sahih']);
  set contextTranslations(List<String> ids) {
    _prefs.setStringList('context_translations', ids);
    notifyListeners();
  }

  /// Translation ids shown on the Verse screen; may be empty.
  static const verseTranslationsDefault = [
    'en.pickthall-meaning-1930',
    'en.sahih',
    'en.wahiduddin-khan-goodword-2016',
    'en.yusuf-ali-commentary-1938',
    'ur.jalandhry',
    'ur.maududi',
  ];
  List<String> get verseTranslations =>
      keptTranslations(_prefs.getStringList('verse_translations') ?? verseTranslationsDefault);
  set verseTranslations(List<String> ids) {
    _prefs.setStringList('verse_translations', ids);
    notifyListeners();
  }

  /// The dictionaries on the Word screen, top first: each of [dictionaries] once (the user, 2026-12-23); one
  /// added later joins at the end of a saved order.
  static const dictionaries = ['salmone', 'lane', 'lisan', 'mufradat', 'nihaya'];
  List<String> get dictionaryOrder {
    final saved = [
      for (final d in _prefs.getStringList('dictionary_order') ?? const <String>[])
        if (dictionaries.contains(d)) d,
    ];
    return [...saved.toSet(), ...dictionaries.where((d) => !saved.contains(d))];
  }

  set dictionaryOrder(List<String> order) {
    _prefs.setStringList('dictionary_order', order);
    notifyListeners();
  }

  /// On the Verse screen, colour each Arabic word and the words matched to it in every translation
  /// that has word-by-word matches (code/docs/word-matching.md).
  bool get colourWords => _prefs.getBool('colour_words') ?? false;
  set colourWords(bool on) {
    _prefs.setBool('colour_words', on);
    notifyListeners();
  }

  /// On the hadith screen, hide the numbers and marks the copy or the print puts in the text (issue 104):
  /// on by default (the user, 2026-12-26).
  bool get hidePrintMarks => _prefs.getBool('hide_print_marks') ?? true;
  set hidePrintMarks(bool on) {
    _prefs.setBool('hide_print_marks', on);
    notifyListeners();
  }

  /// The division the Contextual view reads by (table division; 'ruku' today).
  String get divisionId => _prefs.getString('division') ?? 'ruku';
  set divisionId(String id) {
    _prefs.setString('division', id);
    notifyListeners();
  }

  /// Multipliers for text whose default size differs from the slider's.
  double get arabicScale => arabicSize / arabicDefault;
  double get englishScale => englishSize / englishDefault;
}

enum ReadingView { page, contextual }

class SettingsScope extends InheritedNotifier<Settings> {
  const SettingsScope({super.key, required Settings settings, required super.child}) : super(notifier: settings);
}

/// Paper, ink and accent colours for the light and dark themes.
@immutable
class Palette extends ThemeExtension<Palette> {
  const Palette({required this.paper, required this.ink, required this.accent});
  final Color paper, ink, accent;

  static const light = Palette(paper: Color(0xFFFFFBF0), ink: Color(0xFF1C1B17), accent: Color(0xFF2E6B4F));
  static const dark = Palette(paper: Color(0xFF17160F), ink: Color(0xFFE8E2D2), accent: Color(0xFF8CC7A4));

  static Palette of(BuildContext context) => Theme.of(context).extension<Palette>()!;

  @override
  Palette copyWith({Color? paper, Color? ink, Color? accent}) =>
      Palette(paper: paper ?? this.paper, ink: ink ?? this.ink, accent: accent ?? this.accent);

  @override
  Palette lerp(Palette? other, double t) => other == null
      ? this
      : Palette(
          paper: Color.lerp(paper, other.paper, t)!,
          ink: Color.lerp(ink, other.ink, t)!,
          accent: Color.lerp(accent, other.accent, t)!,
        );
}

/// The font that draws what the main fonts (Hafs, the system's) lack, such as the honorific
/// ligatures. Text styles inherit it from the theme, except a span that names its own font: the
/// engine then replaces the whole list, so such a span names this font too (hafsSpan).
const arabicFallback = 'NotoNaskhArabic';

/// The font of text that names none (English, the interface): Android's own name for its system
/// font. The theme's default, Roboto, is not a font name on the phone, so the engine skipped it and
/// started at [arabicFallback]: spaces and punctuation came from Noto Naskh, letters from the
/// system font, and a lit band had marks at each space (Noto's taller line). The engine adds the
/// system font only when no font in the list exists.
const latinFamily = 'sans-serif';

ThemeData themeFor(Palette p, Brightness b) => ThemeData(
  brightness: b,
  fontFamily: latinFamily,
  fontFamilyFallback: const [arabicFallback],
  colorScheme: ColorScheme.fromSeed(seedColor: p.accent, brightness: b, surface: p.paper),
  scaffoldBackgroundColor: p.paper,
  appBarTheme: AppBarTheme(backgroundColor: p.paper, foregroundColor: p.ink, elevation: 0),
  extensions: [p],
);

/// Sample texts for the size previews: the basmala and its translation.
const _arabicSample =
    '\u0628\u0650\u0633\u0652\u0645\u0650 \u0671\u0644\u0644\u0651\u064E\u0647\u0650 '
    '\u0671\u0644\u0631\u0651\u064E\u062D\u0652\u0645\u064E\u0640\u0670\u0646\u0650 '
    '\u0671\u0644\u0631\u0651\u064E\u062D\u0650\u064A\u0645\u0650';
const _englishSample = 'In the name of God, the Most Gracious, the Most Merciful.';

/// The two text-size sliders, each with a preview. Used on the Settings
/// screen and in the "Aa" sheet of the Verse and Word screens.
class TextSizeControls extends StatelessWidget {
  const TextSizeControls({super.key});

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    final pal = Palette.of(context);
    final label = Theme.of(context).textTheme.titleSmall;
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text('Arabic text  ·  ${s.arabicSize.round()}', style: label),
          Slider(
            key: const ValueKey('arabic_size'),
            value: s.arabicSize,
            min: Settings.arabicMin,
            max: Settings.arabicMax,
            divisions: (Settings.arabicMax - Settings.arabicMin).round() ~/ 2,
            onChanged: (v) => s.arabicSize = v,
          ),
          Text(
            _arabicSample,
            textDirection: TextDirection.rtl,
            style: TextStyle(fontFamily: 'Hafs', fontSize: s.arabicSize, height: 1.7, color: pal.ink),
          ),
          const SizedBox(height: 16),
          Text('English text  ·  ${s.englishSize.round()}', style: label),
          Slider(
            key: const ValueKey('english_size'),
            value: s.englishSize,
            min: Settings.englishMin,
            max: Settings.englishMax,
            divisions: (Settings.englishMax - Settings.englishMin).round(),
            onChanged: (v) => s.englishSize = v,
          ),
          Text(
            _englishSample,
            style: TextStyle(fontSize: s.englishSize, height: 1.5, color: pal.ink),
          ),
        ],
      ),
    );
  }
}

/// Opens the text-size sliders in a sheet over the current screen.
void showTextSizeSheet(BuildContext context) => showModalBottomSheet<void>(
  context: context,
  showDragHandle: true,
  builder: (_) => const Padding(padding: EdgeInsets.fromLTRB(20, 0, 20, 24), child: TextSizeControls()),
);

/// The "Aa" app-bar button that opens [showTextSizeSheet].
Widget textSizeAction(BuildContext context) => IconButton(
  key: const ValueKey('text_size'),
  icon: const Icon(Icons.format_size),
  tooltip: 'Text size',
  onPressed: () => showTextSizeSheet(context),
);

/// The Settings page: sections of rows. To add a setting, write its control
/// in your feature's own file (as contextual/contextual_settings.dart does)
/// and add one line for it to the section it belongs to below.
class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key, this.content});

  /// The content database, for rows that list what it holds (translations,
  /// divisions). Without it those rows are left out.
  final Content? content;

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    final source = content == null ? null : ContextSource.of(content!);
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text('Settings', textDirection: TextDirection.ltr),
        actions: closeAction(context),
      ),
      body: Directionality(
        textDirection: TextDirection.ltr,
        child: ListView(
          key: const ValueKey('settings_list'),
          padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
          children: [
            SettingsSection(
              title: 'Reading',
              children: [
                const MushafChoiceControl(),
                const SizedBox(height: 16),
                const ReadingViewControl(),
                if (source != null) DivisionControl(source: source),
              ],
            ),
            if (source != null)
              SettingsSection(
                title: 'Translations',
                children: [
                  VerseTranslationsControl(content: content!),
                  ContextTranslationsControl(source: source),
                ],
              ),
            const SettingsSection(title: 'Dictionaries', children: [DictionaryOrderControl()]),
            const SettingsSection(title: 'Hadith', children: [HadithMarksControl()]),
            if (Edits.current.canEdit)
              SettingsSection(
                title: 'Verifying',
                children: [
                  const VerifierControl(),
                  if (content != null) ProgressTile(content: content!),
                ],
              ),
            SettingsSection(
              title: 'Appearance',
              children: [
                Text('Theme', style: Theme.of(context).textTheme.titleSmall),
                const SizedBox(height: 8),
                SegmentedButton<ThemeMode>(
                  key: const ValueKey('theme'),
                  segments: const [
                    ButtonSegment(value: ThemeMode.system, label: Text('Device'), icon: Icon(Icons.brightness_auto)),
                    ButtonSegment(value: ThemeMode.light, label: Text('Light'), icon: Icon(Icons.light_mode)),
                    ButtonSegment(value: ThemeMode.dark, label: Text('Dark'), icon: Icon(Icons.dark_mode)),
                  ],
                  selected: {s.themeMode},
                  onSelectionChanged: (v) => s.themeMode = v.first,
                ),
                const SizedBox(height: 8),
                SwitchListTile(
                  key: const ValueKey('colour_words'),
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Colour matched words'),
                  subtitle: const Text('On the Verse screen: each Arabic word and its words in the translations'),
                  value: s.colourWords,
                  onChanged: (v) => s.colourWords = v,
                ),
                const SizedBox(height: 16),
                const TextSizeControls(),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// A titled group of rows on the Settings page, with a rule above it.
class SettingsSection extends StatelessWidget {
  const SettingsSection({super.key, required this.title, required this.children});
  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 12),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: 12, bottom: 12),
          child: Text(
            title.toUpperCase(),
            style: Theme.of(context).textTheme.labelMedium
                ?.copyWith(color: Palette.of(context).accent, letterSpacing: 1.2),
          ),
        ),
        ...children,
        const Divider(height: 32),
      ],
    ),
  );
}
