import 'package:material_ui/material_ui.dart';

import 'settings.dart';

/// The text sizes after a pinch: both sizes times the same [ratio] (the fingers' distance now over
/// their distance when the pinch began), each within its own minimum and maximum, to half a point.
(double arabic, double english) pinchSizes(double arabic, double english, double ratio) {
  double fit(double v, double lo, double hi) => ((v * ratio).clamp(lo, hi) * 2).roundToDouble() / 2;
  return (fit(arabic, Settings.arabicMin, Settings.arabicMax), fit(english, Settings.englishMin, Settings.englishMax));
}

/// Two fingers pinching out make the text of [child] bigger, pinching in smaller: the same sizes as
/// the "Aa" sliders (Settings.arabicSize and englishSize), so they move too and are kept. One finger
/// scrolls and swipes as before; while two are down, [child]'s scrolling and swiping stop, so a pinch
/// neither scrolls nor turns the page. Not for the Mushaf page, where a pinch zooms the page.
class PinchTextSize extends StatefulWidget {
  const PinchTextSize({super.key, required this.child});
  final Widget child;

  @override
  State<PinchTextSize> createState() => _PinchTextSizeState();
}

class _PinchTextSizeState extends State<PinchTextSize> {
  final _points = <int, Offset>{};
  double? _startDistance;
  double _startArabic = 0, _startEnglish = 0;

  bool get _pinching => _startDistance != null;

  double get _distance {
    final p = _points.values.take(2).toList();
    return (p[0] - p[1]).distance;
  }

  void _start() {
    final s = Settings.of(context);
    setState(() => _startDistance = _distance);
    _startArabic = s.arabicSize;
    _startEnglish = s.englishSize;
  }

  void _down(PointerDownEvent e) {
    _points[e.pointer] = e.position;
    if (_points.length == 2) _start();
  }

  void _move(PointerMoveEvent e) {
    if (!_points.containsKey(e.pointer)) return;
    _points[e.pointer] = e.position;
    final start = _startDistance;
    if (start == null || _points.length < 2 || start < 1) return;
    final (arabic, english) = pinchSizes(_startArabic, _startEnglish, _distance / start);
    final s = Settings.of(context);
    if (arabic != s.arabicSize) s.arabicSize = arabic;
    if (english != s.englishSize) s.englishSize = english;
  }

  void _up(PointerEvent e) {
    _points.remove(e.pointer);
    if (_points.length >= 2) {
      _start();
    } else if (_pinching) {
      setState(() => _startDistance = null);
    }
  }

  @override
  Widget build(BuildContext context) => Listener(
    onPointerDown: _down,
    onPointerMove: _move,
    onPointerUp: _up,
    onPointerCancel: _up,
    // Always the same tree, so that switching scrolling off keeps the child's state (its page, its
    // scroll offset).
    child: ScrollConfiguration(
      behavior: _pinching
          ? ScrollConfiguration.of(context).copyWith(physics: const NeverScrollableScrollPhysics())
          : ScrollConfiguration.of(context),
      child: widget.child,
    ),
  );
}
