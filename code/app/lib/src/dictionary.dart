import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'lane_html.dart';
import 'lisan.dart';
import 'lookup.dart';
import 'open_at.dart';
import 'pinch.dart';
import 'salmone.dart';
import 'settings.dart';
import 'shamela_dict.dart';

enum DictionaryTab { lane, salmone, lisan, mufradat, nihaya }

/// Dictionary entry screen for a root, one tab per dictionary: Lane's whole
/// entry and Salmone's, every passage in order, with the passages that explain
/// the word it was opened from marked; and Lisan al-'Arab's, al-Mufradat's and al-Nihaya's entries, in Arabic.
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
    this.mufradatFocus,
    this.nihayaFocus,
  });
  final Content content;
  final String rootBw, rootAr;
  final Set<int> marked; // dict_segment ids
  final Set<int> markedSalmone; // salmone_segment ids
  final DictionaryTab tab; // shown first
  final LisanFocus? lisanFocus; // the word the Lisan tab opens at or marks
  final LisanFocus? mufradatFocus, nihayaFocus; // the same for al-Mufradat and al-Nihaya

  @override
  State<DictionaryScreen> createState() => _DictionaryScreenState();
}

class _DictionaryScreenState extends State<DictionaryScreen> {
  List<LaneEntry>? _entries;
  List<SalmoneEntry>? _salmone;
  List<LisanEntry>? _lisan, _mufradat, _nihaya;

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
    widget.content.lane().then((db) => shamelaEntries(db, mufradat, widget.rootBw)).then((e) {
      if (mounted) setState(() => _mufradat = e);
    });
    widget.content.lane().then((db) => shamelaEntries(db, nihaya, widget.rootBw)).then((e) {
      if (mounted) setState(() => _nihaya = e);
    });
  }

  @override
  Widget build(BuildContext context) {
    final direction = Directionality.of(context);
    // Lane on the left, then Salmone, Lisan, al-Mufradat and al-Nihaya, in the tab row and when swiping;
    // the entries themselves keep the app's direction (the Arabic ones are right to left).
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
                TabBar(
                  isScrollable: true,
                  tabAlignment: TabAlignment.start,
                  tabs: [
                    const Tab(key: ValueKey('tab_lane'), text: 'Lane'),
                    const Tab(key: ValueKey('tab_salmone'), text: 'Salmone'),
                    const Tab(key: ValueKey('tab_lisan'), text: 'Lis\u0101n'),
                    Tab(key: const ValueKey('tab_mufradat'), text: mufradat.tab),
                    Tab(key: const ValueKey('tab_nihaya'), text: nihaya.tab),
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
                for (final (book, entries, focus) in [
                  (mufradat, _mufradat, widget.mufradatFocus),
                  (nihaya, _nihaya, widget.nihayaFocus),
                ])
                  page(
                    LisanView(
                      entries: entries,
                      onWord: lookupIn(widget.content),
                      focus: focus,
                      name: book.id,
                      title: book.title,
                      short: book.title,
                      citation: book.citation,
                      explainsHere: book.explainsHere,
                    ),
                  ),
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
        : _laneList(entries, text, accent);
  }

  /// Every entry's heading and passages, opened at the first passage that explains the word.
  Widget _laneList(List<LaneEntry> entries, TextStyle text, Color accent) {
    final items = [
      for (final e in entries) ...[(e, null), for (final s in e.segments) (e, s)],
    ];
    return OpenAtList(
      key: const ValueKey('dictionary'),
      itemCount: items.length,
      start: OpenAtList.firstMarked(items.length, (i) => widget.marked.contains(items[i].$2?.$1)),
      itemBuilder: (context, i) {
        final (e, s) = items[i];
        if (s == null) {
          return Padding(
            padding: const EdgeInsets.only(top: 12, bottom: 4),
            child: Text(
              '${e.rootAr}   (Lane ${e.page ?? e.sourceRef})',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.w600, color: accent),
            ),
          );
        }
        final (id, _, html) = s;
        return MarkedPassage(
          key: ValueKey('lane_passage_$id'),
          marked: widget.marked.contains(id),
          child: Text.rich(laneSpan(html, text, labelColor: accent), textDirection: TextDirection.ltr),
        );
      },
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
