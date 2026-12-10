import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'arabic.dart';
import 'content.dart';
import 'perf.dart';
import 'word.dart';

/// Verse screen (plan section 2): the verse in Arabic, each word tappable,
/// then the translations. X closes back to the page.
class VerseScreen extends StatefulWidget {
  const VerseScreen({super.key, required this.content, required this.surah, required this.ayah, this.tapped});
  final Content content;
  final int surah, ayah;
  final Stopwatch? tapped; // started when the verse was tapped, for the 200 ms criterion

  @override
  State<VerseScreen> createState() => _VerseScreenState();
}

class _VerseScreenState extends State<VerseScreen> {
  VerseData? _data;

  @override
  void initState() {
    super.initState();
    widget.content.verse(widget.surah, widget.ayah).then((d) {
      if (!mounted) return;
      setState(() => _data = d);
      if (widget.tapped != null) Perf.afterFrame('verse_open', widget.tapped!);
    });
  }

  void _openWord(VerseWord w) {
    final sw = Stopwatch()..start();
    Navigator.of(context).push(SlideFromRight((_) => WordScreen(content: widget.content, wordKey: w.key, tapped: sw)));
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.content.surahs[widget.surah - 1];
    final d = _data;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Text('${s.nameLatin} ${widget.surah}:${widget.ayah}', textDirection: TextDirection.ltr),
        actions: closeAction(context),
      ),
      body: d == null
          ? const SizedBox.expand()
          : ListView(
              key: const ValueKey('verse'),
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
              children: [
                Wrap(
                  spacing: 10,
                  runSpacing: 6,
                  children: [
                    for (final w in d.words)
                      InkWell(
                        key: ValueKey('vw_${w.key}'),
                        borderRadius: BorderRadius.circular(6),
                        onTap: w.isEnd ? null : () => _openWord(w),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 2),
                          child: Text(
                            w.text,
                            style: TextStyle(
                              fontFamily: 'Hafs',
                              fontSize: 30,
                              height: 1.7,
                              color: w.isEnd ? accent : ink,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
                const Divider(height: 32),
                for (final t in d.translations) ...[
                  Text(
                    t.translator,
                    textDirection: TextDirection.ltr,
                    style: Theme.of(context).textTheme.labelMedium?.copyWith(color: accent),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    t.text,
                    textDirection: t.rtl ? TextDirection.rtl : TextDirection.ltr,
                    style: TextStyle(fontSize: t.rtl ? 18 : 16, height: 1.5),
                  ),
                  const SizedBox(height: 18),
                ],
                Text(
                  'Page ${d.page} · ${arabicDigits(d.page)}',
                  textDirection: TextDirection.ltr,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ],
            ),
    );
  }
}
