import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'settings.dart';
import 'surah_art.dart';
import 'word.dart';

/// [text] in the Hafs font, except the Arabic comma, semicolon and question mark,
/// which Hafs lacks (it draws a dotted circle): those in the default font.
TextSpan hafsSpan(String text, TextStyle style) {
  final out = <TextSpan>[];
  for (final m in RegExp(r'[\u060C\u061B\u061F]+|[^\u060C\u061B\u061F]+').allMatches(text)) {
    final t = m[0]!;
    final punct = RegExp(r'^[\u060C\u061B\u061F]').hasMatch(t);
    out.add(
      TextSpan(
        text: t,
        style: punct ? null : const TextStyle(fontFamily: 'Hafs'),
      ),
    );
  }
  return TextSpan(style: style, children: out);
}

/// A hadith collection: its books (kitab) in the order of the print. A book
/// opens the hadith view at its first hadith.
class CollectionScreen extends StatefulWidget {
  const CollectionScreen({super.key, required this.content, required this.collection});
  final Content content;
  final HadithCollection collection;

  @override
  State<CollectionScreen> createState() => _CollectionScreenState();
}

class _CollectionScreenState extends State<CollectionScreen> {
  List<HadithBook>? _books;
  Object? _error;

  @override
  void initState() {
    super.initState();
    // The first time, this copies the hadith database out of the APK (a few seconds).
    widget.content
        .hadithBooks(widget.collection.id)
        .then(
          (b) => mounted ? setState(() => _books = b) : null,
          onError: (Object e) => mounted ? setState(() => _error = e) : null,
        );
  }

  Future<void> _open(HadithBook b) async {
    final keys = await widget.content.hadithKeys(widget.collection.id, b.bookNo);
    if (!mounted || keys.isEmpty) return;
    await Navigator.of(context).push(
      SlideFromRight(
        (_) => HadithScreen(content: widget.content, collection: widget.collection, book: b, keys: keys, index: 0),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final books = _books;
    final theme = Theme.of(context).textTheme;
    final ar = Settings.of(context).arabicScale;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Text(widget.collection.nameAr, style: const TextStyle(fontFamily: 'Hafs', fontSize: 24)),
        actions: closeAction(context),
      ),
      body: _error != null
          ? Center(child: Text('Could not open the hadith database:\n$_error', textDirection: TextDirection.ltr))
          : books == null
          ? const Center(child: CircularProgressIndicator())
          : ListView.separated(
              key: const ValueKey('books'),
              itemCount: books.length,
              separatorBuilder: (_, _) => const Divider(height: 1),
              itemBuilder: (context, i) {
                final b = books[i];
                final range = b.first == null ? '' : (b.first == b.last ? '${b.first}' : '${b.first}–${b.last}');
                return InkWell(
                  key: ValueKey('book_${b.bookNo}'),
                  onTap: () => _open(b),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    child: Row(
                      children: [
                        // the print's own book number (Muslim's Iman is 1; its introduction has none)
                        if (int.tryParse(b.number ?? '') case final n?)
                          SurahNumber(n)
                        else
                          const SizedBox.square(dimension: 36),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              // Bukhari's book names are not in Arabic yet (the print digitisation
                              // has none): the English name leads instead.
                              if (b.titleAr.isNotEmpty)
                                Text.rich(hafsSpan(b.titleAr, TextStyle(fontSize: 22 * ar, height: 1.6)))
                              else if (b.titleEn != null)
                                Text(
                                  b.titleEn!,
                                  textDirection: TextDirection.ltr,
                                  textAlign: TextAlign.right,
                                  style: theme.titleMedium,
                                ),
                              Text(
                                [
                                  if (b.titleEn != null && b.titleAr.isNotEmpty) b.titleEn!,
                                  '${b.count} hadith${range.isEmpty ? '' : ' · $range'}',
                                ].join('\n'),
                                textDirection: TextDirection.ltr,
                                style: theme.bodySmall?.copyWith(height: 1.35),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
    );
  }
}

/// One hadith per screen; swipe for the next or previous hadith of the book.
/// The chain of narrators (isnad) is lighter than the text (matn); every word
/// opens the Word page. Below: every number the hadith has, and the English.
class HadithScreen extends StatefulWidget {
  const HadithScreen({
    super.key,
    required this.content,
    required this.collection,
    required this.book,
    required this.keys,
    required this.index,
  });
  final Content content;
  final HadithCollection collection;
  final HadithBook book;
  final List<String> keys;
  final int index;

  @override
  State<HadithScreen> createState() => _HadithScreenState();
}

class _HadithScreenState extends State<HadithScreen> {
  late final PageController _controller = PageController(initialPage: widget.index);
  late int _current = widget.index;
  final Map<String, String> _numbers = {};

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final keys = widget.keys;
    final number = _numbers[keys[_current]] ?? '';
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Text(
          '${widget.collection.nameEn.replaceFirst('Sahih ', '')} $number  \u00B7  ${_current + 1} / ${keys.length}',
          textDirection: TextDirection.ltr,
        ),
        actions: [textSizeAction(context), ...closeAction(context)],
      ),
      body: PageView.builder(
        key: const ValueKey('hadiths'),
        controller: _controller,
        itemCount: keys.length,
        onPageChanged: (i) => setState(() => _current = i),
        itemBuilder: (context, i) => _HadithBody(
          key: ValueKey('hadith_${keys[i]}'),
          content: widget.content,
          hadithKey: keys[i],
          onLoaded: (d) {
            if (_numbers[d.key] != d.number && mounted) setState(() => _numbers[d.key] = d.number);
          },
        ),
      ),
    );
  }
}

class _HadithBody extends StatefulWidget {
  const _HadithBody({super.key, required this.content, required this.hadithKey, required this.onLoaded});
  final Content content;
  final String hadithKey;
  final void Function(HadithData) onLoaded;

  @override
  State<_HadithBody> createState() => _HadithBodyState();
}

class _HadithBodyState extends State<_HadithBody> {
  HadithData? _data;

  static const _schemeNames = {
    'print_number': 'Number in the print',
    'abd_al_baqi': "'Abd al-Baqi",
    'print_vol_page': 'Print volume:page',
    'sunnah_com': 'sunnah.com',
    'sunnah_com_inbook': 'sunnah.com book:hadith',
    'abd_al_baqi_fawaz': "'Abd al-Baqi (sunnah.com)",
    'sanadset': 'Sanadset',
  };

  @override
  void initState() {
    super.initState();
    widget.content.hadithData(widget.hadithKey).then((d) {
      if (!mounted) return;
      setState(() => _data = d);
      WidgetsBinding.instance.addPostFrameCallback((_) => widget.onLoaded(d));
    });
  }

  void _openWord(HadithData d, int index) {
    Navigator.of(context)
        .push(SlideFromRight((_) => WordScreen(content: widget.content, wordKeys: d.wordKeys, index: index)));
  }

  @override
  Widget build(BuildContext context) {
    final d = _data;
    if (d == null) return const SizedBox.expand();
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final theme = Theme.of(context).textTheme;
    final isnad = pal.ink.withValues(alpha: 0.55);
    // schemes in a fixed order, values of one scheme joined
    final refs = <String, List<String>>{};
    for (final r in d.refs) {
      refs.putIfAbsent(r.$1, () => []).add(r.$2);
    }
    return ListView(
      key: const ValueKey('hadith'),
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
      children: [
        if (d.chapterTitle.isNotEmpty)
          Text.rich(
            hafsSpan(d.chapterTitle, TextStyle(fontSize: size.arabicSize * 0.75, height: 1.6, color: pal.accent)),
            key: const ValueKey('chapter_title'),
          ),
        if (d.firstInChapter && d.chapterIntro.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text.rich(
              hafsSpan(d.chapterIntro, TextStyle(fontSize: size.arabicSize * 0.7, height: 1.7, color: isnad)),
            ),
          ),
        if (d.chapterTitle.isNotEmpty) const Divider(height: 20),
        Wrap(
          spacing: 7,
          runSpacing: 4,
          children: [
            for (final (i, w) in d.words.indexed)
              InkWell(
                key: ValueKey('hw_${d.key}#${w.position}'),
                borderRadius: BorderRadius.circular(6),
                onTap: () => _openWord(d, i),
                // Punctuation in the default font: Hafs has no Arabic comma (it draws a dotted circle).
                child: Text.rich(
                  TextSpan(
                    style: TextStyle(fontSize: size.arabicSize * 0.85, height: 1.8, color: w.isIsnad ? isnad : pal.ink),
                    children: [
                      if (w.pre.isNotEmpty)
                        TextSpan(
                          text: w.pre,
                          style: TextStyle(fontSize: size.arabicSize * 0.6),
                        ),
                      TextSpan(
                        text: w.text,
                        style: const TextStyle(fontFamily: 'Hafs'),
                      ),
                      if (w.post.isNotEmpty)
                        TextSpan(
                          text: w.post,
                          style: TextStyle(fontSize: size.arabicSize * 0.6),
                        ),
                    ],
                  ),
                ),
              ),
          ],
        ),
        const Divider(height: 32),
        Directionality(
          textDirection: TextDirection.ltr,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              for (final s in [..._schemeNames.keys, ...refs.keys.where((k) => !_schemeNames.containsKey(k))])
                if (refs[s] != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 2),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        SizedBox(width: 190, child: Text(_schemeNames[s] ?? s, style: theme.bodySmall)),
                        Expanded(child: Text(refs[s]!.join(', '), style: theme.bodySmall)),
                      ],
                    ),
                  ),
              const SizedBox(height: 16),
              for (final e in d.english) ...[
                Text('${e.$1} · sunnah.com ${e.$2}', style: theme.labelMedium?.copyWith(color: pal.accent)),
                const SizedBox(height: 4),
                Text(e.$3, style: TextStyle(fontSize: 16 * size.englishScale, height: 1.5)),
                const SizedBox(height: 18),
              ],
              if (d.english.isEmpty) Text('No English translation is matched to this hadith.', style: theme.bodySmall),
            ],
          ),
        ),
      ],
    );
  }
}
