import 'package:material_ui/material_ui.dart';

import 'settings.dart';
import 'words/word_tags.dart';

/// Urdu text, always in Noto Nastaliq Urdu (code/app/fonts/, SIL Open Font
/// License), in a copy that draws the word Allah from its plain letters. There is no font setting: the app offers no font choice for any
/// script.
///
/// Urdu is shown in one place today, the Urdu translations on the Verse
/// screen. Every place that shows Urdu uses [UrduText] or [urduStyle].

/// Family name of the bundled font.
const nastaliqFamily = 'NotoNastaliqUrdu';

/// Nastaliq stacks its letters diagonally and its marks reach far above and
/// below the line, so it needs far more line height than Naskh (1.5).
const nastaliqHeight = 2.1;

/// Base size of Urdu text, in points, before the reader's text-size scale.
/// Nastaliq's letters are small for their em, so it is set a little larger
/// than the 18 that Naskh used.
const nastaliqSize = 20.0;

/// The style of Urdu text. [scale] is the reader's text size
/// ([Settings.englishScale]).
TextStyle urduStyle({double scale = 1.0, Color? color}) =>
    TextStyle(fontFamily: nastaliqFamily, fontSize: nastaliqSize * scale, height: nastaliqHeight, color: color);

/// The word Allah: Urdu sources store lam, lam, heh, without the shadda and dagger alif the font
/// needs for its calligraphic ligature. The bundled font is a copy with one added rule that
/// draws those letters as the ligature (code/pipeline/font_allah.py), so the stored text is
/// shown as it is, in text fields too.

/// Urdu text: right to left, in Noto Nastaliq Urdu, at the reader's text size.
class UrduText extends StatelessWidget {
  const UrduText(this.text, {super.key});
  final String text;

  @override
  Widget build(BuildContext context) {
    final t = TaggedText.parse(text).shown;
    final style = urduStyle(scale: Settings.of(context).englishScale);
    if (t.underlines.isEmpty) return Text(t.plain, textDirection: TextDirection.rtl, style: style);
    return Text.rich(
      TextSpan(children: t.looks(0, t.plain.length)),
      textDirection: TextDirection.rtl,
      style: style,
    );
  }
}
