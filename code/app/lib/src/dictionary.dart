import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'lane_html.dart';
import 'settings.dart';

/// Dictionary entry screen: Lane's whole entry for a root, every passage in
/// order. The passages that explain the word it was opened from are marked.
class DictionaryScreen extends StatefulWidget {
  const DictionaryScreen({
    super.key,
    required this.content,
    required this.rootBw,
    required this.rootAr,
    this.marked = const {},
  });
  final Content content;
  final String rootBw, rootAr;
  final Set<int> marked; // dict_segment ids

  @override
  State<DictionaryScreen> createState() => _DictionaryScreenState();
}

class _DictionaryScreenState extends State<DictionaryScreen> {
  List<LaneEntry>? _entries;

  @override
  void initState() {
    super.initState();
    widget.content.laneEntries(widget.rootBw).then((e) {
      if (mounted) setState(() => _entries = e);
    });
  }

  @override
  Widget build(BuildContext context) {
    final entries = _entries;
    final pal = Palette.of(context);
    final accent = pal.accent;
    final text = TextStyle(fontSize: 15 * Settings.of(context).englishScale, height: 1.45, color: pal.ink);
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Row(
          children: [
            const Text("Lane's Lexicon", textDirection: TextDirection.ltr),
            const Spacer(),
            Text(widget.rootAr, style: const TextStyle(fontFamily: 'Hafs', fontSize: 22)),
          ],
        ),
        actions: closeAction(context),
      ),
      body: entries == null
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
                        final marked = widget.marked.contains(id);
                        return Container(
                          margin: const EdgeInsets.only(bottom: 10),
                          padding: marked ? const EdgeInsets.all(8) : EdgeInsets.zero,
                          decoration: marked
                              ? BoxDecoration(
                                  color: accent.withValues(alpha: 0.08),
                                  borderRadius: BorderRadius.circular(6),
                                )
                              : null,
                          child: Text.rich(laneSpan(html, text, labelColor: accent), textDirection: TextDirection.ltr),
                        );
                      },
                    ),
                  ),
                const SliverToBoxAdapter(child: SizedBox(height: 32)),
              ],
            ),
    );
  }
}
