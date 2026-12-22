import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'lane_html.dart';
import 'lisan.dart';
import 'lookup.dart';
import 'pinch.dart';
import 'salmone.dart';
import 'settings.dart';

enum DictionaryTab { lane, salmone, lisan }

/// Dictionary entry screen for a root, one tab per dictionary: Lane's whole
/// entry and Salmone's, every passage in order, with the passages that explain
/// the word it was opened from marked; and Lisan al-'Arab's entries, in Arabic.
class DictionaryScreen extends StatefulWidget {
  const DictionaryScreen({
    super.key,
    required this.content,
    required this.rootBw,
    required this.rootAr,
    this.marked = const {},
    this.markedSalmone = const {},
    this.tab = DictionaryTab.lane,
    this.lisanFocus,
  });
  final Content content;
  final String rootBw, rootAr;
  final Set<int> marked; // dict_segment ids
  final Set<int> markedSalmone; // salmone_segment ids
  final DictionaryTab tab; // shown first
  final LisanFocus? lisanFocus; // the word the Lisan tab opens at or marks

  @override
  State<DictionaryScreen> createState() => _DictionaryScreenState();
}

class _DictionaryScreenState extends State<DictionaryScreen> {
  List<LaneEntry>? _entries;
  List<SalmoneEntry>? _salmone;
  List<LisanEntry>? _lisan;

  @override
  void initState() {
    super.initState();
    widget.content.laneEntries(widget.rootBw).then((e) {
      if (mounted) setState(() => _entries = e);
    });
    widget.content.lane().then((db) => salmoneEntries(db, widget.rootBw)).then((e) {
      if (mounted) setState(() => _salmone = e);
    });
    widget.content.lane().then((db) => lisanEntries(db, widget.rootBw)).then((e) {
      if (mounted) setState(() => _lisan = e);
    });
  }

  @override
  Widget build(BuildContext context) {
    final direction = Directionality.of(context);
    // Lane on the left, then Salmone, then Lisan, in the tab row and when swiping; the
    // entries themselves keep the app's direction (Lisan's text is right to left).
    Widget ltr(Widget child) => Directionality(textDirection: TextDirection.ltr, child: child);
    Widget page(Widget child) => _KeepAlive(
      child: Directionality(textDirection: direction, child: child),
    );
    return DefaultTabController(
      length: DictionaryTab.values.length,
      initialIndex: widget.tab.index,
      child: PinchTextSize(
        child: Scaffold(
          appBar: AppBar(
            automaticallyImplyLeading: false,
            title: Row(
              children: [
                const Text('Dictionary', textDirection: TextDirection.ltr),
                const Spacer(),
                Text(widget.rootAr, style: const TextStyle(fontFamily: 'Hafs', fontSize: 22)),
              ],
            ),
            actions: closeAction(context),
            bottom: PreferredSize(
              preferredSize: const Size.fromHeight(kTextTabBarHeight),
              child: ltr(
                const TabBar(
                  tabs: [
                    Tab(key: ValueKey('tab_lane'), text: 'Lane'),
                    Tab(key: ValueKey('tab_salmone'), text: 'Salmone'),
                    Tab(key: ValueKey('tab_lisan'), text: 'Lis\u0101n'),
                  ],
                ),
              ),
            ),
          ),
          body: ltr(
            TabBarView(
              children: [
                page(_lane(context)),
                page(SalmoneView(entries: _salmone, marked: widget.markedSalmone)),
                page(LisanView(entries: _lisan, onWord: lookupIn(widget.content), focus: widget.lisanFocus)),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _lane(BuildContext context) {
    final entries = _entries;
    final pal = Palette.of(context);
    final accent = pal.accent;
    final text = TextStyle(fontSize: 15 * Settings.of(context).englishScale, height: 1.45, color: pal.ink);
    return entries == null
        ? const SizedBox.expand()
        : entries.isEmpty
        ? const Center(child: Text('No Lane entry is linked to this root.', textDirection: TextDirection.ltr))
        : CustomScrollView(
            key: const ValueKey('dictionary'),
            slivers: [
              for (final e in entries)
                SliverPadding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  sliver: SliverList.builder(
                    itemCount: e.segments.length + 1,
                    itemBuilder: (context, i) {
                      if (i == 0) {
                        return Padding(
                          padding: const EdgeInsets.only(top: 12, bottom: 4),
                          child: Text(
                            '${e.rootAr}   (Lane ${e.page ?? e.sourceRef})',
                            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w600, color: accent),
                          ),
                        );
                      }
                      final (id, _, html) = e.segments[i - 1];
                      return MarkedPassage(
                        marked: widget.marked.contains(id),
                        child: Text.rich(laneSpan(html, text, labelColor: accent), textDirection: TextDirection.ltr),
                      );
                    },
                  ),
                ),
              const SliverToBoxAdapter(child: SizedBox(height: 32)),
            ],
          );
  }
}

/// Keeps a tab's scroll position while the other tab is shown.
class _KeepAlive extends StatefulWidget {
  const _KeepAlive({required this.child});
  final Widget child;

  @override
  State<_KeepAlive> createState() => _KeepAliveState();
}

class _KeepAliveState extends State<_KeepAlive> with AutomaticKeepAliveClientMixin {
  @override
  bool get wantKeepAlive => true;

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return widget.child;
  }
}
