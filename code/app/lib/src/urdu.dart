import 'package:material_ui/material_ui.dart';

import 'settings.dart';

/// Urdu text: the font choice, the style and the Settings control.
///
/// Urdu is shown in one place today, the Urdu translations on the Verse
/// screen. Every place that shows Urdu takes its style from [urduStyle], so
/// the "Urdu font" setting reaches all of them.

/// Family name of the bundled font (code/app/fonts/, SIL Open Font License).
const nastaliqFamily = 'NotoNastaliqUrdu';

/// Nastaliq stacks its letters diagonally and its marks reach far above and
/// below the line, so it needs far more line height than Naskh (1.5).
const nastaliqHeight = 2.1;
const _systemHeight = 1.5;

/// Base size of Urdu text, in points, before the reader's text-size scale.
/// Nastaliq's letters are small for their em, so it is set a little larger.
const _nastaliqSize = 20.0;
const _systemSize = 18.0;

/// The style of Urdu text in the chosen font. [scale] is the reader's text
/// size ([Settings.englishScale]).
TextStyle urduStyle(UrduFont font, {double scale = 1.0, Color? color}) => switch (font) {
  UrduFont.nastaliq => TextStyle(
    fontFamily: nastaliqFamily,
    fontSize: _nastaliqSize * scale,
    height: nastaliqHeight,
    color: color,
  ),
  UrduFont.system => TextStyle(fontSize: _systemSize * scale, height: _systemHeight, color: color),
};

/// Urdu text: right to left, in the font chosen in Settings. Redraws when the
/// choice changes.
class UrduText extends StatelessWidget {
  const UrduText(this.text, {super.key});
  final String text;

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    return Text(
      text,
      textDirection: TextDirection.rtl,
      style: urduStyle(s.urduFont, scale: s.englishScale),
    );
  }
}

/// A short Urdu sample for the preview ("In the name of God, the Most
/// Gracious, the Most Merciful"), as escapes: source files hold no Arabic.
const urduSample =
    '\u0634\u0631\u0648\u0639 \u0627\u0644\u0644\u06C1 \u06A9\u06D2 '
    '\u0646\u0627\u0645 \u0633\u06D2 \u062C\u0648 \u0628\u06C1\u062A '
    '\u0645\u06C1\u0631\u0628\u0627\u0646 \u0646\u06C1\u0627\u06CC\u062A '
    '\u0631\u062D\u0645 \u0648\u0627\u0644\u0627 \u06C1\u06D2\u06D4';

/// The "Urdu font" choice with a preview, for the Settings screen.
class UrduFontControl extends StatelessWidget {
  const UrduFontControl({super.key});

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    final pal = Palette.of(context);
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Urdu font', style: Theme.of(context).textTheme.titleSmall),
          const SizedBox(height: 8),
          SegmentedButton<UrduFont>(
            key: const ValueKey('urdu_font'),
            segments: const [
              ButtonSegment(value: UrduFont.nastaliq, label: Text('Noto Nastaliq')),
              ButtonSegment(value: UrduFont.system, label: Text('Current font')),
            ],
            selected: {s.urduFont},
            onSelectionChanged: (v) => s.urduFont = v.first,
          ),
          const SizedBox(height: 8),
          Text(
            urduSample,
            key: const ValueKey('urdu_preview'),
            textDirection: TextDirection.rtl,
            style: urduStyle(s.urduFont, scale: s.englishScale, color: pal.ink),
          ),
        ],
      ),
    );
  }
}
