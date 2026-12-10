import 'package:material_ui/material_ui.dart';

/// Pinch to zoom one Mushaf page (plan section 9.1), so small vowel marks
/// can be read on a small screen. At normal size a one-finger swipe still
/// turns the page; once zoomed in, one finger moves around the page and
/// [onZoomed] tells the pager to stop turning. Pinching back to normal size,
/// or the reset button, returns the page to normal.
class ZoomablePage extends StatefulWidget {
  const ZoomablePage({super.key, required this.child, required this.onZoomed, this.maxScale = 4});
  final Widget child;
  final ValueChanged<bool> onZoomed;
  final double maxScale;

  @override
  State<ZoomablePage> createState() => _ZoomablePageState();
}

class _ZoomablePageState extends State<ZoomablePage> {
  final TransformationController _t = TransformationController();
  bool _zoomed = false;

  @override
  void initState() {
    super.initState();
    _t.addListener(_check);
  }

  @override
  void dispose() {
    if (_zoomed) widget.onZoomed(false);
    _t.dispose();
    super.dispose();
  }

  void _check() {
    final zoomed = _t.value.getMaxScaleOnAxis() > 1.01;
    if (zoomed == _zoomed) return;
    setState(() => _zoomed = zoomed);
    widget.onZoomed(zoomed);
  }

  void _reset() => _t.value = Matrix4.identity();

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        Positioned.fill(
          child: InteractiveViewer(
            transformationController: _t,
            minScale: 1,
            maxScale: widget.maxScale,
            panEnabled: _zoomed,
            // Nothing to clip at normal size; the pager clips while turning.
            clipBehavior: _zoomed ? Clip.hardEdge : Clip.none,
            onInteractionEnd: (_) {
              if (_t.value.getMaxScaleOnAxis() < 1.08) _reset(); // nearly back: snap to normal
            },
            child: widget.child,
          ),
        ),
        if (_zoomed)
          PositionedDirectional(
            end: 12,
            bottom: 12,
            child: FloatingActionButton.small(
              key: const ValueKey('zoom_reset'),
              tooltip: 'Normal size',
              onPressed: _reset,
              child: const Icon(Icons.zoom_in_map),
            ),
          ),
      ],
    );
  }
}
