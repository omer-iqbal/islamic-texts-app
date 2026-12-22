import 'package:material_ui/material_ui.dart';

/// A dictionary tab's items (entry headings and passages) as one scrolling list that opens at
/// item [start], the first passage that explains the word: what comes before it is above, as if
/// the reader had scrolled down to it. With [start] 0 it opens at the top.
class OpenAtList extends StatelessWidget {
  const OpenAtList({
    super.key,
    required this.itemCount,
    required this.itemBuilder,
    this.start = 0,
    this.footer = const SizedBox(height: 32),
  });
  final int itemCount;
  final IndexedWidgetBuilder itemBuilder;
  final int start;
  final Widget footer;

  static const _startKey = ValueKey('open_at_start');
  static const _pad = EdgeInsets.symmetric(horizontal: 16);

  /// The index of the first item [isMarked] says yes to; 0 if none.
  static int firstMarked(int count, bool Function(int index) isMarked) {
    for (var i = 0; i < count; i++) {
      if (isMarked(i)) return i;
    }
    return 0;
  }

  @override
  Widget build(BuildContext context) {
    final at = start.clamp(0, itemCount);
    return CustomScrollView(
      // the slivers before the center one grow upwards: item at-1 sits right above item at
      center: _startKey,
      slivers: [
        if (at > 0)
          SliverPadding(
            padding: _pad,
            sliver: SliverList.builder(itemCount: at, itemBuilder: (c, i) => itemBuilder(c, at - 1 - i)),
          ),
        SliverPadding(
          key: _startKey,
          padding: _pad,
          sliver: SliverList.builder(itemCount: itemCount - at, itemBuilder: (c, i) => itemBuilder(c, at + i)),
        ),
        SliverToBoxAdapter(child: footer),
      ],
    );
  }
}
