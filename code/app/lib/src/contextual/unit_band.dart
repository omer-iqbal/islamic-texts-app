import 'package:material_ui/material_ui.dart';

import '../settings.dart';
import '../verse.dart';
import 'divisions.dart';

/// The band at the top of the verse view opened from the Contextual view:
/// which unit the ayah is in, its place there ("3 of 8", and a tick per
/// ayah), and, as the reader swipes on, when the next unit begins.
class UnitBand extends StatelessWidget {
  const UnitBand({super.key, required this.division, required this.index, required this.ayah, required this.opened});
  final Division division;
  final AyahIndex index;
  final int ayah; // index of the ayah on screen

  /// The unit the verse view was opened in.
  final DivisionUnit opened;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    final u = division.unitAt(ayah);
    final place = ayah - u.first + 1;
    final starts = place == 1 && u.seq != opened.seq;
    final next = division.unit(u.seq + 1);
    final (s1, a1) = index.at(u.first);
    final (s2, a2) = index.at(u.last);
    final range = s1 == s2 ? '$s1:$a1–$a2' : '$s1:$a1–$s2:$a2';
    final String note;
    if (starts) {
      note = '${u.label} begins';
    } else if (place == u.length && next != null) {
      note = 'Last ayah · next: ${next.label}';
    } else {
      note = 'Ayah $place of ${u.length}';
    }
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Material(
        key: const ValueKey('unit_band'),
        color: pal.accent.withValues(alpha: starts ? 0.22 : 0.07),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 6, 16, 8),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      '${u.label} · $range',
                      key: const ValueKey('unit_band_unit'),
                      style: theme.labelLarge?.copyWith(fontWeight: starts ? FontWeight.bold : null),
                    ),
                  ),
                  Text(
                    note,
                    key: const ValueKey('unit_band_note'),
                    style: theme.labelMedium?.copyWith(
                      color: pal.accent,
                      fontWeight: starts ? FontWeight.bold : FontWeight.normal,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              // One tick per ayah, read right to left as the text is.
              Directionality(
                textDirection: TextDirection.rtl,
                child: Row(
                  children: [
                    for (var i = u.first; i <= u.last; i++)
                      Expanded(
                        child: Container(
                          height: 4,
                          margin: const EdgeInsets.symmetric(horizontal: 1),
                          decoration: BoxDecoration(
                            // Read so far in the accent; still to come in faint ink.
                            color: i == ayah
                                ? pal.accent
                                : i < ayah
                                ? pal.accent.withValues(alpha: 0.5)
                                : pal.ink.withValues(alpha: 0.12),
                            borderRadius: BorderRadius.circular(2),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
