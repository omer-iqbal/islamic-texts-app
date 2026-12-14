import 'package:material_ui/material_ui.dart';

import 'settings.dart';

/// Urdu text, always in Noto Nastaliq Urdu (code/app/fonts/, SIL Open Font
/// License). There is no font setting: the app offers no font choice for any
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

/// The end of the word Allah: lam, lam, then heh (Urdu heh, or the Arabic heh
/// that some sources use). Alif usually comes before it; in Alhamdulillah it
/// does not.
final _allah = RegExp('\u0644\u0644[\u0647\u06C1]');

/// The same with shadda and dagger alif, which is how the font knows to draw
/// its calligraphic Allah ligature. Without the two marks it draws the letters
/// one by one, and the word looks broken.
const _allahLigature = '\u0644\u0644\u0651\u0670\u06C1';

/// The text to draw: the stored Urdu with the word Allah spelled so that the
/// font draws it as a ligature. The stored text is not changed.
String urduDisplay(String text) => text.replaceAll(_allah, _allahLigature);

/// Urdu text: right to left, in Noto Nastaliq Urdu, at the reader's text size.
class UrduText extends StatelessWidget {
  const UrduText(this.text, {super.key});
  final String text;

  @override
  Widget build(BuildContext context) => Text(
    urduDisplay(text),
    textDirection: TextDirection.rtl,
    style: urduStyle(scale: Settings.of(context).englishScale),
  );
}
