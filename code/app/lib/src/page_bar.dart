import 'package:material_ui/material_ui.dart';

/// The bar at the top of every page (the user, 2026-12-27): the arrow back at the left, the title right after it, so
/// that a long one has room, and the page's own buttons at the right. The interface is English, so the bar runs left
/// to right in the right-to-left app; what is under it ([bottom]) keeps the page's direction.
class PageBar extends StatelessWidget implements PreferredSizeWidget {
  const PageBar({
    super.key,
    required this.title,
    this.side,
    this.end,
    this.actions = const [],
    this.bottom,
    this.height = kToolbarHeight,
    this.back = true,
  });
  final Widget title;

  /// A few words at the right end, in the title's style (the page and juz), shrunk to fit when they are long.
  final Widget? side;

  /// After [side], at the bar's right end: what a study plan adds (where its reading ends, and its menu).
  final Widget? end;
  final List<Widget> actions;
  final PreferredSizeWidget? bottom;
  final double height;

  /// Whether there is a page to go back to: not on the first one.
  final bool back;

  @override
  Size get preferredSize => Size.fromHeight(height + (bottom?.preferredSize.height ?? 0));

  @override
  Widget build(BuildContext context) {
    final below = bottom, side = this.side, end = this.end;
    return Directionality(
      textDirection: TextDirection.ltr,
      child: AppBar(
        automaticallyImplyLeading: false,
        toolbarHeight: height,
        centerTitle: false,
        titleSpacing: back ? 4 : 16,
        leading: back ? const BackArrow() : null,
        // With nothing at the right, the title (the search field too) keeps off the screen's edge.
        title: actions.isEmpty && side == null && end == null
            ? Padding(padding: const EdgeInsets.only(right: 12), child: title)
            : title,
        actions: [
          ...actions,
          if (side != null)
            Padding(
              padding: EdgeInsets.only(right: end == null ? 12 : 6),
              child: ConstrainedBox(
                constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.36),
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  child: DefaultTextStyle(style: Theme.of(context).appBarTheme.titleTextStyle!, child: side),
                ),
              ),
            ),
          ?end,
        ],
        bottom: below == null
            ? null
            : PreferredSize(
                preferredSize: below.preferredSize,
                child: Directionality(textDirection: Directionality.of(context), child: below),
              ),
      ),
    );
  }
}

/// Goes back to the page before. A page that has unsaved typing may ask first.
class BackArrow extends StatelessWidget {
  const BackArrow({super.key});

  @override
  Widget build(BuildContext context) => IconButton(
    key: const ValueKey('back'),
    icon: const Icon(Icons.arrow_back),
    tooltip: 'Back',
    onPressed: () => Navigator.of(context).maybePop(),
  );
}
