import 'dart:math' as math;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'arabic.dart';
import 'content.dart';
import 'verse.dart';

const int pageCount = 604;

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
  late int _page = widget.page;

  Content get content => widget.content;

  @override
  void initState() {
    super.initState();
    content.saveLastPage(_page);
    _preload(_page);
  }

  @override
  void dispose() {
    _controller.dispose();
    _selected.dispose();
    super.dispose();
  }

  /// Data and font for the pages either side, so a swipe never waits.
  void _preload(int page) {
    PageFonts.ensure(1); // basmala glyphs are page 1's
    for (final p in [page, page + 1, page - 1, page + 2, page - 2]) {
      if (p >= 1 && p <= pageCount) {
        PageFonts.ensure(p);
        content.page(p);
      }
    }
    // The header (surah, juz) needs this page's data.
    if (content.cachedPage(page) == null) {
      content.page(page).then((_) {
        if (mounted && _page == page) setState(() {});
      });
    }
  }

  void _onPageChanged(int index) {
    _page = index + 1;
    content.saveLastPage(_page);
    _preload(_page);
    setState(() {});
  }

  Future<void> _openVerse(PageWord w) async {
    final sw = Stopwatch()..start();
    _selected.value = w.ayahKey;
    await Navigator.of(context).push(SlideFromRight((_) => VerseScreen(
          content: content,
          surah: w.surah,
          ayah: w.ayah,
          tapped: sw,
        )));
  }

  @override
  Widget build(BuildContext context) {
    final data = content.cachedPage(_page);
    final surah = data == null ? null : content.surahs[data.surah - 1];
    return Scaffold(
      appBar: AppBar(
        toolbarHeight: 44,
        automaticallyImplyLeading: false,
        titleSpacing: 16,
        title: Row(
          children: [
            Text(surah?.nameAr ?? '', style: const TextStyle(fontFamily: 'Hafs', fontSize: 20)),
            const Spacer(),
            if (data != null)
              Text('$juzWord ${arabicDigits(data.juz)}', style: const TextStyle(fontFamily: 'Hafs', fontSize: 18)),
          ],
        ),
        actions: closeAction(context),
      ),
      body: PageView.builder(
        key: const ValueKey('pages'),
        controller: _controller,
        itemCount: pageCount,
        onPageChanged: _onPageChanged,
        // In RTL the next page comes from the left, as in a printed mushaf.
        itemBuilder: (context, i) => MushafPageView(
          key: ValueKey('page_${i + 1}'),
          content: content,
          page: i + 1,
          selected: _selected,
          onTap: _openVerse,
        ),
      ),
    );
  }
}

/// One mushaf page: waits for its data and font, then draws 15 lines.
class MushafPageView extends StatefulWidget {
  const MushafPageView(
      {super.key, required this.content, required this.page, required this.selected, required this.onTap});
  final Content content;
  final int page;
  final ValueNotifier<String?> selected;
  final void Function(PageWord) onTap;

  @override
  State<MushafPageView> createState() => _MushafPageViewState();
}

class _MushafPageViewState extends State<MushafPageView> {
  PageData? _data;

  @override
  void initState() {
    super.initState();
    final page = widget.page;
    final cached = widget.content.cachedPage(page);
    if (cached != null && PageFonts.isReady(page) && PageFonts.isReady(1)) {
      _data = cached;
    } else {
      Future.wait([widget.content.page(page), PageFonts.ensure(page), PageFonts.ensure(1)]).then((r) {
        if (mounted) setState(() => _data = r[0] as PageData);
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final data = _data;
    return Column(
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
                        data: data,
                        basmala: widget.content.basmalaGlyphs,
                        surahs: widget.content.surahs,
                        selected: selected,
                        onTap: widget.onTap,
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
    );
  }
}

class _PageBody extends StatelessWidget {
  const _PageBody(
      {required this.data, required this.basmala, required this.surahs, required this.selected, required this.onTap});
  final PageData data;
  final List<String> basmala;
  final List<Surah> surahs;
  final String? selected;
  final void Function(PageWord) onTap;

  static final Map<int, double> _sizeAtWidth = {}; // page -> font size per unit width

  /// One font size for the whole page: the size at which the widest
  /// justified line just fits [width], capped so lines fit [lineHeight].
  static double fontSize(PageData data, double width, double lineHeight) {
    final perWidth = _sizeAtWidth[data.page] ??= () {
      const ref = 100.0;
      var widest = 0.0;
      for (final line in data.lines) {
        if (line.type != 'ayah' || line.centered) continue;
        var w = 0.0;
        for (final word in line.words) {
          final tp = TextPainter(
            text: TextSpan(text: word.glyph, style: TextStyle(fontFamily: 'p${data.page}', fontSize: ref)),
            textDirection: TextDirection.rtl,
          )..layout();
          w += tp.width;
        }
        w += ref * 0.12 * (line.words.length - 1); // smallest gap between words
        widest = math.max(widest, w);
      }
      return widest == 0 ? 0.0 : ref / widest;
    }();
    final byWidth = perWidth == 0 ? lineHeight * 0.5 : perWidth * width;
    return math.min(byWidth, lineHeight * 0.62);
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(builder: (context, box) {
      const lines = 15;
      final lineHeight = box.maxHeight / lines;
      final size = fontSize(data, box.maxWidth, lineHeight);
      final style = TextStyle(fontFamily: 'p${data.page}', fontSize: size, color: ink, height: 1.0);
      final short = data.lines.length < lines; // pages 1 and 2: 8 lines, centred on the page
      final children = [for (final l in data.lines) SizedBox(height: lineHeight, child: _line(l, style, size))];
      return Column(
        mainAxisAlignment: short ? MainAxisAlignment.center : MainAxisAlignment.start,
        children: children,
      );
    });
  }

  Widget _line(PageLine line, TextStyle style, double size) {
    switch (line.type) {
      case 'surah_name':
        final s = surahs[line.surah! - 1];
        return Center(
          child: Container(
            width: double.infinity,
            margin: EdgeInsets.symmetric(vertical: size * 0.08),
            decoration: BoxDecoration(
              border: Border.all(color: accent.withValues(alpha: 0.6), width: 1.2),
              borderRadius: BorderRadius.circular(6),
              color: accent.withValues(alpha: 0.06),
            ),
            alignment: Alignment.center,
            child: Text('$surahWord ${s.nameAr}',
                style: TextStyle(fontFamily: 'Hafs', fontSize: size * 0.62, color: ink, height: 1.2)),
          ),
        );
      case 'basmallah':
        return Center(
          child: Wrap(
            spacing: size * 0.25,
            children: [for (final g in basmala) Text(g, style: style.copyWith(fontFamily: 'p1'))],
          ),
        );
      default:
        final words = [
          for (final w in line.words)
            GestureDetector(
              key: ValueKey('w_${w.key}'),
              behavior: HitTestBehavior.opaque,
              onTap: () => onTap(w),
              child: DecoratedBox(
                decoration: BoxDecoration(
                  color: w.ayahKey == selected ? accent.withValues(alpha: 0.16) : null,
                  borderRadius: BorderRadius.circular(3),
                ),
                child: Text(w.glyph, style: style, textDirection: TextDirection.rtl),
              ),
            ),
        ];
        return OverflowBox(
          maxHeight: double.infinity,
          child: line.centered
              ? Wrap(alignment: WrapAlignment.center, spacing: size * 0.18, children: words)
              : Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: words),
        );
    }
  }
}
