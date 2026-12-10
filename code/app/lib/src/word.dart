import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'lane_html.dart';
import 'perf.dart';

/// Word screen (plan section 2): the word, its segments with root, lemma and
/// part of speech (QAC), then Lane's entry for each root. Swipe for the next
/// or previous word of the verse. X returns to the Verse screen.
class WordScreen extends StatefulWidget {
  const WordScreen({super.key, required this.content, required this.wordKeys, required this.index, this.tapped});
  final Content content;
  final List<String> wordKeys; // the verse's words, in reading order
  final int index;
  final Stopwatch? tapped;

  @override
  State<WordScreen> createState() => _WordScreenState();
}

class _WordScreenState extends State<WordScreen> {
  late final PageController _controller = PageController(initialPage: widget.index);
  late int _current = widget.index;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final keys = widget.wordKeys;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Text('${keys[_current]}   ${_current + 1} / ${keys.length}', textDirection: TextDirection.ltr),
        actions: closeAction(context),
      ),
      body: PageView.builder(
        key: const ValueKey('words'),
        controller: _controller,
        itemCount: keys.length,
        onPageChanged: (i) => setState(() => _current = i),
        itemBuilder: (context, i) => _WordBody(
          key: ValueKey('word_${keys[i]}'),
          content: widget.content,
          wordKey: keys[i],
          tapped: i == widget.index ? widget.tapped : null,
        ),
      ),
    );
  }
}

class _WordBody extends StatefulWidget {
  const _WordBody({super.key, required this.content, required this.wordKey, this.tapped});
  final Content content;
  final String wordKey;
  final Stopwatch? tapped;

  @override
  State<_WordBody> createState() => _WordBodyState();
}

class _WordBodyState extends State<_WordBody> {
  WordData? _data;
  List<LaneEntry>? _lane;

  @override
  void initState() {
    super.initState();
    widget.content.word(widget.wordKey).then((d) {
      if (!mounted) return;
      setState(() => _data = d);
      if (widget.tapped != null) Perf.afterFrame('word_open', widget.tapped!);
      final sw = Stopwatch()..start();
      Future.wait([for (final r in d.roots.where((r) => r.$3 == 'QAC')) widget.content.laneEntries(r.$1)])
          .then((lists) {
            if (!mounted) return;
            setState(() => _lane = [for (final l in lists) ...l]);
            Perf.afterFrame('word_lane_shown', sw);
          });
    });
  }

  @override
  Widget build(BuildContext context) {
    final d = _data;
    final theme = Theme.of(context).textTheme;
    return d == null
        ? const SizedBox.expand()
        : CustomScrollView(
            key: const ValueKey('word'),
            slivers: [
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                sliver: SliverList.list(
                  children: [
                    Center(
                      child: Text(d.text, style: const TextStyle(fontFamily: 'Hafs', fontSize: 44, height: 1.6)),
                    ),
                    const SizedBox(height: 8),
                    for (final s in d.segments)
                      Card(
                        elevation: 0,
                        color: accent.withValues(alpha: 0.05),
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(s.formAr, style: const TextStyle(fontFamily: 'Hafs', fontSize: 26, height: 1.4)),
                              const SizedBox(width: 16),
                              Expanded(
                                child: Directionality(
                                  textDirection: TextDirection.ltr,
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text('${s.posLabel} (${s.type.toLowerCase()})', style: theme.titleSmall),
                                      if (s.rootAr != null) _pair('Root', s.rootAr!),
                                      if (s.lemmaAr != null) _pair('Lemma', s.lemmaAr!),
                                      if (s.features.isNotEmpty) Text(s.features.join(' · '), style: theme.bodySmall),
                                    ],
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    const SizedBox(height: 12),
                    Text("Lane's Lexicon", textDirection: TextDirection.ltr, style: theme.titleMedium),
                    const SizedBox(height: 4),
                    if (_lane == null)
                      const Text('Loading...', textDirection: TextDirection.ltr)
                    else if (_lane!.isEmpty)
                      Text(
                        d.roots.isEmpty
                            ? 'This word has no root.'
                            : 'No Lane entry under this exact root yet (linking comes with script 07).',
                        textDirection: TextDirection.ltr,
                        style: theme.bodySmall,
                      ),
                  ],
                ),
              ),
              if (_lane != null)
                for (final e in _lane!)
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
                              style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w600, color: accent),
                            ),
                          );
                        }
                        final (_, html) = e.segments[i - 1];
                        return Padding(
                          padding: const EdgeInsets.only(bottom: 10),
                          child: Text.rich(
                            laneSpan(html, const TextStyle(fontSize: 15, height: 1.45, color: ink), labelColor: accent),
                            textDirection: TextDirection.ltr,
                          ),
                        );
                      },
                    ),
                  ),
              const SliverToBoxAdapter(child: SizedBox(height: 32)),
            ],
          );
  }

  Widget _pair(String label, String arabic) => Padding(
    padding: const EdgeInsets.only(top: 2),
    child: Row(
      children: [
        SizedBox(width: 56, child: Text(label)),
        Text(
          arabic,
          textDirection: TextDirection.rtl,
          style: const TextStyle(fontFamily: 'Hafs', fontSize: 20),
        ),
      ],
    ),
  );
}
