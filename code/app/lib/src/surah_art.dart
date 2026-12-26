import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'settings.dart';

/// The text that the QUL surah-name fonts draw as surah [n]'s name
/// (a ligature): "surah001" .. "surah114".
String surahLigature(int n) => 'surah${'$n'.padLeft(3, '0')}';

/// Surah [n]'s name in calligraphy (QUL surah-name v1). Screen readers get
/// [nameAr], the name as text.
class SurahName extends StatelessWidget {
  const SurahName(this.n, this.nameAr, {super.key, required this.size, this.color});
  final int n;
  final String nameAr;
  final double size;
  final Color? color;

  @override
  Widget build(BuildContext context) => Semantics(
    label: nameAr,
    excludeSemantics: true,
    child: Text(
      surahLigature(n),
      textDirection: TextDirection.ltr, // the ligature's letters; the glyph itself is Arabic
      maxLines: 1,
      style: TextStyle(
        fontFamily: 'SurahName',
        fontSize: size,
        height: 1.25,
        leadingDistribution: TextLeadingDistribution.even,
        color: color ?? Palette.of(context).ink,
      ),
    ),
  );
}

/// The surah number in an eight-pointed star, as in printed mushaf indexes.
class SurahNumber extends StatelessWidget {
  const SurahNumber(this.n, {super.key, this.size = 36});
  final int n;
  final double size;

  @override
  Widget build(BuildContext context) {
    final accent = Palette.of(context).accent;
    return SizedBox.square(
      dimension: size,
      child: CustomPaint(
        painter: _StarPainter(accent),
        child: Center(
          child: Text(
            '$n',
            style: TextStyle(fontSize: size * (n > 99 ? 0.3 : 0.36), fontWeight: FontWeight.w600, color: accent),
          ),
        ),
      ),
    );
  }
}

class _StarPainter extends CustomPainter {
  _StarPainter(this.color);
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    final r = size.shortestSide / 2 * 0.86;
    final square = Rect.fromCenter(center: c, width: r * 1.5, height: r * 1.5);
    final fill = Paint()..color = color.withValues(alpha: 0.08);
    final line = Paint()
      ..color = color.withValues(alpha: 0.7)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.1;
    for (final turn in [0.0, math.pi / 4]) {
      canvas.save();
      canvas.translate(c.dx, c.dy);
      canvas.rotate(turn);
      canvas.translate(-c.dx, -c.dy);
      canvas.drawRect(square, fill);
      canvas.drawRect(square, line);
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(_StarPainter old) => old.color != color;
}

/// A surah's header on a Mushaf page: "surah + name" in calligraphy (QUL
/// surah-name v2) in a framed band with an ornament at each end.
class SurahHeaderBand extends StatelessWidget {
  const SurahHeaderBand(this.n, this.nameAr, {super.key});
  final int n;
  final String nameAr;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    return LayoutBuilder(
      builder: (context, box) {
        final h = box.maxHeight;
        return CustomPaint(
          painter: _BandPainter(pal.accent),
          // The font's line box is much taller than its glyphs: draw large,
          // centred, and let the line box overflow the band.
          child: Center(
            child: OverflowBox(
              maxHeight: double.infinity,
              maxWidth: math.max(0, box.maxWidth - h * 2.4),
              child: Semantics(
                label: nameAr,
                excludeSemantics: true,
                child: Text(
                  surahLigature(n),
                  textDirection: TextDirection.ltr,
                  maxLines: 1,
                  style: TextStyle(fontFamily: 'SurahHeader', fontSize: h * 1.06, height: 1, color: pal.ink),
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}

class _BandPainter extends CustomPainter {
  _BandPainter(this.color);
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final h = size.height;
    final band = Rect.fromLTWH(0, h * 0.08, size.width, h * 0.84);
    final outer = RRect.fromRectAndRadius(band, Radius.circular(h * 0.18));
    final inner = outer.deflate(h * 0.09);
    canvas.drawRRect(outer, Paint()..color = color.withValues(alpha: 0.07));
    final line = Paint()
      ..color = color.withValues(alpha: 0.75)
      ..style = PaintingStyle.stroke;
    canvas.drawRRect(outer, line..strokeWidth = 1.4);
    canvas.drawRRect(inner, line..strokeWidth = 0.7);
    // An ornament at each end: a diamond within a diamond.
    for (final x in [h * 0.62, size.width - h * 0.62]) {
      final c = Offset(x, h / 2);
      for (final (r, fill) in [(h * 0.3, false), (h * 0.14, true)]) {
        final path = Path()
          ..moveTo(c.dx, c.dy - r)
          ..lineTo(c.dx + r, c.dy)
          ..lineTo(c.dx, c.dy + r)
          ..lineTo(c.dx - r, c.dy)
          ..close();
        canvas.drawPath(
          path,
          fill
              ? (Paint()..color = color.withValues(alpha: 0.75))
              : (Paint()
                  ..color = color.withValues(alpha: 0.75)
                  ..style = PaintingStyle.stroke
                  ..strokeWidth = 1.1),
        );
      }
    }
  }

  @override
  bool shouldRepaint(_BandPainter old) => old.color != color;
}
