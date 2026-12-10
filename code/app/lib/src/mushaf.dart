import 'dart:math' as math;

import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'arabic.dart';
import 'content.dart';
import 'perf.dart';
import 'settings.dart';
import 'verse.dart';
import 'zoom.dart';

const int pageCount = 604;
const int linesPerPage = 15;

/// Loads the V1 page fonts (p1..p604) on demand. Page N is drawn with font
/// family 'pN'; every word's glyph code belongs to its page's font.
class PageFonts {
  static final Map<int, Future<void>> _loading = {};
  static final Set<int> _ready = {};

  static bool isReady(int page) => _ready.contains(page);

  static Future<void> ensure(int page) => _loading.putIfAbsent(page, () async {
    final loader = FontLoader('p$page')..addFont(rootBundle.load('assets/fonts/v1/p$page.ttf'));
    await loader.load();
    _ready.add(page);
  });
}

class MushafScreen extends StatefulWidget {
  const MushafScreen({super.key, required this.content, required this.page, this.ayah});
  final Content content;
  final int page;
  final String? ayah; // highlight this ayah ('s:a') when opened from search

  @override
  State<MushafScreen> createState() => _MushafScreenState();
}

class _MushafScreenState extends State<MushafScreen> {
  late final PageController _controller = PageController(initialPage: widget.page - 1);
  late final ValueNotifier<String?> _selected = ValueNotifier(widget.ayah);
  late final ValueNotifier<int> _page = ValueNotifier(widget.page);
  // Neighbour pages drawn once, hidden under the current page, so their
  // layout is cached and their font's glyphs are rasterised before a swipe.
  final List<int> _warm = [];
  final Set<int> _warmed = {};
  bool _turning = false;
  bool _zoomed = false; // a page is pinched in: one finger moves the page, not to the next

  Content get content => widget.content;

  @override
  void initState() {
    super.initState();
    content.saveLastPage(widget.page);
    _settled(widget.page);
  }

  @override
  void dispose() {
    _controller.dispose();
    _selected.dispose();
    _page.dispose();
    super.dispose();
  }

  /// Work for the pages around [page], done only once a swipe has ended.
  void _settled(int page) {
    PageFonts.ensure(1); // basmala glyphs are page 1's
    for (final p in [page, page + 1, page - 1, page + 2, page - 2]) {
      if (p >= 1 && p <= pageCount) {
        PageFonts.ensure(p);
        content.page(p);
      }
    }
    if (content.cachedPage(page) == null) {
      content.page(page).then((_) {
        if (mounted) setState(() {});
      });
    }
    for (final p in [page + 1, page - 1]) {
      if (p < 1 || p > pageCount || _warmed.contains(p)) continue;
      _warmed.add(p);
      Future.wait([content.page(p), PageFonts.ensure(p), PageFonts.ensure(1)]).then((_) {
        if (mounted && !_turning) setState(() => _warm.add(p));
        if (_turning) _warmed.remove(p); // try again after this swipe
      });
    }
  }

  void _warmDone(int page) {
    if (mounted) setState(() => _warm.remove(page));
  }

  bool _onScroll(ScrollNotification n) {
    if (n.depth != 0) return false;
    if (n is ScrollStartNotification) {
      _turning = true;
      Perf.turnStart();
    } else if (n is ScrollEndNotification) {
      _turning = false;
      Perf.turnEnd();
      content.saveLastPage(_page.value);
      _settled(_page.value);
    }
    return false;
  }

  Future<void> _openVerse(PageWord w) async {
    final sw = Stopwatch()..start();
    _selected.value = w.ayahKey;
    await Navigator.of(context)
        .push(SlideFromRight((_) => VerseScreen(content: content, surah: w.surah, ayah: w.ayah, tapped: sw)));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        toolbarHeight: 44,
        automaticallyImplyLeading: false,
        titleSpacing: 16,
        title: ValueListenableBuilder<int>(
          valueListenable: _page,
          builder: (context, page, _) {
            final data = content.cachedPage(page);
            final surah = data == null ? null : content.surahs[data.surah - 1];
            return Row(
              children: [
                Text(surah?.nameAr ?? '', style: const TextStyle(fontFamily: 'Hafs', fontSize: 20)),
                const Spacer(),
                if (data != null)
                  Text('$juzWord ${arabicDigits(data.juz)}', style: const TextStyle(fontFamily: 'Hafs', fontSize: 18)),
              ],
            );
          },
        ),
        actions: closeAction(context),
      ),
      body: Stack(
        children: [
          for (final p in _warm)
            Positioned.fill(
              key: ValueKey('warm_$p'),
              child: IgnorePointer(
                child: ExcludeSemantics(
                  child: _WarmPage(
                    onDone: () => _warmDone(p),
                    child: MushafPageView(content: content, page: p, selected: _selected, onTap: (_) {}),
                  ),
                ),
              ),
            ),
          NotificationListener<ScrollNotification>(
            onNotification: _onScroll,
            child: PageView.builder(
              key: const ValueKey('pages'),
              controller: _controller,
              itemCount: pageCount,
              physics: _zoomed ? const NeverScrollableScrollPhysics() : null,
              // Cheap: the header listens to _page; everything else waits for the swipe to end.
              onPageChanged: (i) => _page.value = i + 1,
              // In RTL the next page comes from the left, as in a printed mushaf.
              itemBuilder: (context, i) => ZoomablePage(
                onZoomed: (z) {
                  if (mounted && z != _zoomed) setState(() => _zoomed = z);
                },
                child: MushafPageView(
                  key: ValueKey('page_${i + 1}'),
                  content: content,
                  page: i + 1,
                  selected: _selected,
                  onTap: _openVerse,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Draws [child] for one frame, then reports [onDone].
class _WarmPage extends StatefulWidget {
  const _WarmPage({required this.child, required this.onDone});
  final Widget child;
  final VoidCallback onDone;

  @override
  State<_WarmPage> createState() => _WarmPageState();
}

class _WarmPageState extends State<_WarmPage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => widget.onDone());
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

/// One mushaf page: waits for its data and font, then draws 15 lines.
class MushafPageView extends StatefulWidget {
  const MushafPageView({
    super.key,
    required this.content,
    required this.page,
    required this.selected,
    required this.onTap,
  });
  final Content content;
  final int page;
  final ValueNotifier<String?> selected;
  final void Function(PageWord) onTap;

  @override
  State<MushafPageView> createState() => _MushafPageViewState();
}

class _MushafPageViewState extends State<MushafPageView> {
  PageData? _data;
  final Map<String, TapGestureRecognizer> _taps = {};

  @override
  void initState() {
    super.initState();
    final page = widget.page;
    final cached = widget.content.cachedPage(page);
    if (cached != null && PageFonts.isReady(page) && PageFonts.isReady(1)) {
      _setData(cached);
    } else {
      Future.wait([widget.content.page(page), PageFonts.ensure(page), PageFonts.ensure(1)]).then((r) {
        if (mounted) setState(() => _setData(r[0] as PageData));
      });
    }
  }

  void _setData(PageData data) {
    _data = data;
    for (final line in data.lines) {
      for (final w in line.words) {
        _taps[w.key] = TapGestureRecognizer()..onTap = () => widget.onTap(w);
      }
    }
  }

  @override
  void dispose() {
    for (final t in _taps.values) {
      t.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final data = _data;
    return ColoredBox(
      color: Palette.of(context).paper, // opaque, so warm-up pages underneath stay hidden
      child: Column(
        children: [
          Expanded(
            child: data == null
                ? const SizedBox.expand()
                : Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 10),
                    child: RepaintBoundary(
                      child: ValueListenableBuilder<String?>(
                        valueListenable: widget.selected,
                        builder: (context, selected, _) => _PageBody(
                          key: ValueKey('ready_${widget.page}'),
                          data: data,
                          basmala: widget.content.basmalaGlyphs,
                          surahs: widget.content.surahs,
                          selected: selected,
                          taps: _taps,
                        ),
                      ),
                    ),
                  ),
          ),
          Padding(
            padding: const EdgeInsets.only(bottom: 6, top: 2),
            child: Text(arabicDigits(widget.page), style: const TextStyle(fontFamily: 'Hafs', fontSize: 16)),
          ),
        ],
      ),
    );
  }
}

/// Font size for a page and the extra word spacing that justifies each line.
class _PageLayout {
  _PageLayout(this.fontSize, this.wordSpacing);
  final double fontSize;
  final Map<int, double> wordSpacing; // line -> extra space per gap (justified lines)

  static final Map<String, _PageLayout> _cache = {};

  /// One font size for the whole page: the size at which the widest
  /// justified line just fits [width], capped so lines fit [lineHeight].
  /// Each line is measured once as a paragraph at a reference size; widths
  /// scale with the font size.
  static _PageLayout of(PageData data, double width, double lineHeight) {
    final key = '${data.page}:${width.round()}:${lineHeight.round()}';
    return _cache[key] ??= () {
      const ref = 100.0;
      final measured = <int, (double width, int gaps)>{};
      var size = double.infinity;
      for (final line in data.lines) {
        if (line.type != 'ayah' || line.centered || line.words.length < 2) continue;
        final tp = TextPainter(
          text: TextSpan(
            text: line.words.map((w) => w.glyph).join(' '),
            style: TextStyle(fontFamily: 'p${data.page}', fontSize: ref),
          ),
          textDirection: TextDirection.rtl,
          maxLines: 1,
        )..layout();
        measured[line.line] = (tp.width, line.words.length - 1);
        size = math.min(size, ref * width / tp.width);
        tp.dispose();
      }
      size = math.min(size.isFinite ? size : lineHeight * 0.5, lineHeight * 0.62);
      return _PageLayout(size, {
        for (final e in measured.entries) e.key: math.max(0, (width - e.value.$1 * size / ref) / e.value.$2),
      });
    }();
  }
}

/// One word's glyph on a page. [wordKey] ('s:a:w') lets tests find and tap it.
class WordSpan extends TextSpan {
  const WordSpan({required this.wordKey, super.text, super.recognizer, super.style});
  final String wordKey;
}

class _PageBody extends StatelessWidget {
  const _PageBody({
    super.key,
    required this.data,
    required this.basmala,
    required this.surahs,
    required this.selected,
    required this.taps,
  });
  final PageData data;
  final List<String> basmala;
  final List<Surah> surahs;
  final String? selected;
  final Map<String, TapGestureRecognizer> taps;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, box) {
        final lineHeight = box.maxHeight / linesPerPage;
        final layout = _PageLayout.of(data, box.maxWidth, lineHeight);
        final pal = Palette.of(context);
        final style = TextStyle(fontFamily: 'p${data.page}', fontSize: layout.fontSize, color: pal.ink, height: 1.0);
        final short = data.lines.length < linesPerPage; // pages 1 and 2: 8 lines, centred on the page
        return Column(
          mainAxisAlignment: short ? MainAxisAlignment.center : MainAxisAlignment.start,
          children: [
            for (final l in data.lines)
              SizedBox(
                key: ValueKey('line_${data.page}_${l.line}'),
                height: lineHeight,
                width: double.infinity,
                child: _line(l, style, layout, pal),
              ),
          ],
        );
      },
    );
  }

  Widget _line(PageLine line, TextStyle style, _PageLayout layout, Palette pal) {
    final size = layout.fontSize;
    switch (line.type) {
      case 'surah_name':
        final s = surahs[line.surah! - 1];
        return Container(
          margin: EdgeInsets.symmetric(vertical: size * 0.08),
          decoration: BoxDecoration(
            border: Border.all(color: pal.accent.withValues(alpha: 0.6), width: 1.2),
            borderRadius: BorderRadius.circular(6),
            color: pal.accent.withValues(alpha: 0.06),
          ),
          alignment: Alignment.center,
          child: Text(
            '$surahWord ${s.nameAr}',
            style: TextStyle(fontFamily: 'Hafs', fontSize: size * 0.62, color: pal.ink, height: 1.2),
          ),
        );
      case 'basmallah':
        return Center(
          child: Text(
            basmala.join(' '),
            style: style.copyWith(fontFamily: 'p1', wordSpacing: size * 0.15),
            textDirection: TextDirection.rtl,
            maxLines: 1,
            softWrap: false,
          ),
        );
      default:
        final highlight = pal.accent.withValues(alpha: 0.16);
        final spans = <InlineSpan>[];
        for (final w in line.words) {
          if (spans.isNotEmpty) spans.add(const TextSpan(text: ' '));
          spans.add(
            WordSpan(
              wordKey: w.key,
              text: w.glyph,
              recognizer: taps[w.key],
              style: w.ayahKey == selected ? TextStyle(backgroundColor: highlight) : null,
            ),
          );
        }
        final justified = !line.centered && layout.wordSpacing.containsKey(line.line);
        return OverflowBox(
          maxHeight: double.infinity,
          child: Text.rich(
            TextSpan(children: spans),
            style: style.copyWith(wordSpacing: justified ? layout.wordSpacing[line.line] : size * 0.15),
            textAlign: justified ? TextAlign.right : TextAlign.center,
            textDirection: TextDirection.rtl,
            maxLines: 1,
            softWrap: false,
          ),
        );
    }
  }
}
