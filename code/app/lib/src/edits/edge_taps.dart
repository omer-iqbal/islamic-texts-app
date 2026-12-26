import 'package:flutter/rendering.dart' show BoxHitTestResult, RenderProxyBox;
import 'package:flutter/widgets.dart';

/// Lets a tap in the empty margin at the right of a page reach what stands at the edge of its text: a passage
/// menu's three dots are drawn on that edge, and half a finger falls beside it (issue 86).
class EdgeTaps extends SingleChildRenderObjectWidget {
  const EdgeTaps({super.key, this.margin = 16, required super.child});

  /// How wide the page's right margin is.
  final double margin;

  @override
  RenderObject createRenderObject(BuildContext context) => _RenderEdgeTaps(margin);

  @override
  void updateRenderObject(BuildContext context, covariant RenderObject renderObject) =>
      (renderObject as _RenderEdgeTaps).margin = margin;
}

class _RenderEdgeTaps extends RenderProxyBox {
  _RenderEdgeTaps(this.margin);
  double margin;

  @override
  bool hitTest(BoxHitTestResult result, {required Offset position}) {
    final edge = size.width - margin - 1;
    if (position.dx <= edge || !size.contains(position)) return super.hitTest(result, position: position);
    return result.addWithPaintOffset(
      offset: Offset(position.dx - edge, 0),
      position: position,
      hitTest: (result, at) => super.hitTest(result, position: at),
    );
  }
}
