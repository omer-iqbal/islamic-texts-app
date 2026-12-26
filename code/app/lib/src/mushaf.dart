import 'dart:math' as math;

import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'arabic.dart';
import 'content.dart';
import 'mushaf_choice/edition.dart';
import 'perf.dart';
import 'settings.dart';
import 'surah_art.dart';
import 'surah_intro.dart';
import 'verse.dart';
import 'zoom.dart';

const int linesPerPage = 15; // both mushafs (code/docs/indopak-mushaf.md)

/// Page and para numbers: plain digits in the default font. The Hafs font draws Arabic digits inside a
/// small ornamented circle, too small to read on a phone (the user asked for plain numbers, 2026-12-14).
const pageNumberStyle = TextStyle(fontSize: 17, letterSpacing: 0);

/// Loads the V1 page fonts (p1..p604) on demand. Page N is drawn with font
/// family 'pN'; every word's glyph code belongs to its page's font. The
/// IndoPak mushaf draws every page with one font, 'IndoPak' (pubspec.yaml),
/// so it has nothing to load.
class PageFonts {
  static final Map<int, Future<void>> _loading = {};
  static final Set<int> _ready = {};

  static bool isReady(int page, [MushafEdition e = MushafEdition.madinah]) =>
      e == MushafEdition.indopak || _ready.contains(page);

  static Future<void> ensure(int page, [MushafEdition e = MushafEdition.madinah]) => e == MushafEdition.indopak
      ? Future.value()
      : _loading.putIfAbsent(page, () async {
          final loader = FontLoader('p$page')..addFont(rootBundle.load('assets/fonts/v1/p$page.ttf'));
          await loader.load();
          _ready.add(page);
        });

  /// The font family that draws [page]'s words.
  static String family(MushafEdition e, int page) => e == MushafEdition.indopak ? 'IndoPak' : 'p$page';
}

class MushafScreen extends StatefulWidget {
  const MushafScreen({super.key, required this.content, required this.page, this.ayah, this.bar, this.edition});
  final Content content;

  /// A page of [edition]'s mushaf.
  final int page;
  final String? ayah; // highlight this ayah ('s:a') when opened from search

  /// The mushaf to show; null: the one chosen in Settings. A study plan passes its own, so changing
  /// the setting later does not change the plan's pages.
  final MushafEdition? edition;

  /// A bar under the page, built for the page on screen (a study plan's rating bar).
  final Widget Function(BuildContext context, int page)? bar;

  @override
  State<MushafScreen> createState() => _MushafScreenState();
}

class _MushafScreenState extends State<MushafScreen> {
  // [MushafScreen.page] is a page of the chosen mushaf (Content.edition).
  late final int _first = widget.page.clamp(1, pageCount);
  late final PageController _controller = PageController(initialPage: _first - 1);
  late final ValueNotifier<String?> _selected = ValueNotifier(widget.ayah);
  late final ValueNotifier<int> _page = ValueNotifier(_first);
  // Neighbour pages drawn once, hidden under the current page, so their
  // layout is cached and their font's glyphs are rasterised before a swipe.
  final List<int> _warm = [];
  final Set<int> _warmed = {};
  bool _turning = false;
  bool _zoomed = false; // a page is pinched in: one finger moves the page, not to the next

  Content get content => widget.content;
  late final MushafEdition _edition = widget.edition ?? content.edition;
  int get pageCount => _edition.pageCount;

  @override
  void initState() {
    super.initState();
    content.saveLastPage(_first, _edition);
    _settled(_first);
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
    PageFonts.ensure(1, _edition); // basmala glyphs are page 1's
    for (final p in [page, page + 1, page - 1, page + 2, page - 2]) {
      if (p >= 1 && p <= pageCount) {
        PageFonts.ensure(p, _edition);
        content.page(p, _edition);
      }
    }
    if (content.cachedPage(page, _edition) == null) {
      content.page(page, _edition).then((_) {
        if (mounted) setState(() {});
      });
    }
    for (final p in [page + 1, page - 1]) {
      if (p < 1 || p > pageCount || _warmed.contains(p)) continue;
      _warmed.add(p);
      Future.wait([content.page(p, _edition), PageFonts.ensure(p, _edition), PageFonts.ensure(1, _edition)]).then((_) {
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
      content.saveLastPage(_page.value, _edition);
      _settled(_page.value);
    }
    return false;
  }

  Future<void> _openVerse(PageWord w) async {
    final sw = Stopwatch()..start();
    _selected.value = w.ayahKey;
    await Navigator.of(context).push(
      SlideFromRight((_) => VerseScreen(content: content, surah: w.surah, ayah: w.ayah, edition: _edition, tapped: sw)),
    );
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
            final data = content.cachedPage(page, _edition);
            final surah = data == null ? null : content.surahs[data.surah - 1];
            return Row(
              children: [
                // The surah's name opens its page (surah_intro.dart).
                if (surah != null)
                  InkWell(
                    key: ValueKey('surah_title_${surah.id}'),
                    onTap: () => openSurahIntro(context, content, surah.id, edition: _edition),
                    child: Semantics(button: true, child: SurahName(surah.id, surah.nameAr, size: 26)),
                  ),
                const SizedBox(width: 12),
                if (data != null)
                  Expanded(
                    // Shrunk to fit rather than cut, beside a long name or at a large text size.
                    child: FittedBox(
                      fit: BoxFit.scaleDown,
                      alignment: AlignmentDirectional.centerEnd,
                      // Arabic, so not on the line of the bars' English titles (barTitleStyle).
                      child: DefaultTextStyle.merge(
                        style: const TextStyle(
                          fontWeight: FontWeight.w400,
                          height: 1.27,
                          leadingDistribution: TextLeadingDistribution.even,
                        ),
                        child: Row(
                          children: [
                            Text('$juzWord ${arabicDigits(data.juz)}', style: pageNumberStyle),
                            const Text('  \u00B7  ', style: pageNumberStyle),
                            Text('$pageWord ${arabicDigits(page)}', style: pageNumberStyle),
                          ],
                        ),
                      ),
                    ),
                  ),
              ],
            );
          },
        ),
        actions: closeAction(context),
      ),
      bottomNavigationBar: widget.bar == null
          ? null
          : ValueListenableBuilder<int>(
              valueListenable: _page,
              builder: (context, page, _) => widget.bar!(context, page),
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
                    child: MushafPageView(
                      content: content,
                      page: p,
                      edition: _edition,
                      selected: _selected,
                      onTap: (_) {},
                    ),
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
                  edition: _edition,
                  selected: _selected,
                  onTap: _openVerse,
                  onSurah: (s) => openSurahIntro(context, content, s, edition: _edition),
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
    this.edition,
    this.onSurah,
  });
  final Content content;
  final int page;
  final MushafEdition? edition; // null: the one chosen in Settings
  final ValueNotifier<String?> selected;
  final void Function(PageWord) onTap;

  /// A tap on the band where a surah starts on this page: that surah. Null: the band is no button.
  final void Function(int surah)? onSurah;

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
    final e = widget.edition ?? widget.content.edition;
    final cached = widget.content.cachedPage(page, e);
    if (cached != null && PageFonts.isReady(page, e) && PageFonts.isReady(1, e)) {
      _setData(cached);
    } else {
      Future.wait([widget.content.page(page, e), PageFonts.ensure(page, e), PageFonts.ensure(1, e)]).then((r) {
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
                          basmala: data.edition == MushafEdition.indopak
                              ? widget.content.indopakBasmala
                              : widget.content.basmalaGlyphs,
                          surahs: widget.content.surahs,
                          selected: selected,
                          taps: _taps,
                          onSurah: widget.onSurah,
                        ),
                      ),
                    ),
                  ),
          ),
          Padding(
            padding: const EdgeInsets.only(bottom: 6, top: 2),
            child: Text(arabicDigits(widget.page), style: pageNumberStyle),
          ),
        ],
      ),
    );
  }
}

/// Font size for a page and the word spacing that justifies each line.
class PageLayout {
  PageLayout(this.fontSize, this.wordSpacing, this.plainSpacing);
  final double fontSize;
  final Map<int, double> wordSpacing; // line -> space added (or, if negative, taken) per gap (justified lines)
  final double plainSpacing; // space added per gap on centred lines

  /// How far an IndoPak line's word gaps may shrink, as a share of the font's space. At the full space the
  /// widest line of a page sets a small font size and every other line is stretched; printed IndoPak mushafs
  /// set words much closer (the user asked for less space between words, 2026-12-14).
  static const indoPakMinGap = 0.25;

  static final Map<String, PageLayout> _cache = {};

  /// One font size for the whole page: the size at which the widest
  /// justified line just fits [width] (IndoPak: with its gaps at their
  /// narrowest), capped so lines fit [lineHeight]. Each line is measured
  /// once as a paragraph at a reference size; widths scale with the font size.
  static PageLayout of(PageData data, double width, double lineHeight) {
    final key = '${data.edition.name}:${data.page}:${width.round()}:${lineHeight.round()}';
    return _cache[key] ??= () {
      const ref = 100.0;
      final family = PageFonts.family(data.edition, data.page);
      final indopak = data.edition == MushafEdition.indopak;
      // The part of each gap that may be taken away: none in the Madinah pages, drawn to fit their lines.
      final squeeze = indopak ? (1 - indoPakMinGap) * _width(' ', family, ref) : 0.0;
      final measured = <int, (double width, int gaps)>{};
      var size = double.infinity;
      for (final line in data.lines) {
        if (line.type != 'ayah' || line.centered || line.words.length < 2) continue;
        final text = line.words.map((w) => w.glyph).join(' ');
        final natural = _width(text, family, ref);
        // The gaps that take word spacing: in the Madinah pages, the spaces between words. In the IndoPak
        // pages, measured: some spaces (inside the words written in two parts, a word and its pause mark)
        // do not take it, and counting them pushed lines past the page edge.
        final gaps = indopak
            ? ((_width(text, family, ref, wordSpacing: ref) - natural) / ref).round()
            : ' '.allMatches(text).length;
        if (gaps == 0) continue;
        measured[line.line] = (natural, gaps);
        size = math.min(size, ref * width / (natural - gaps * squeeze));
      }
      size = math.min(size.isFinite ? size : lineHeight * 0.5, lineHeight * 0.62);
      return PageLayout(size, {
        for (final e in measured.entries) e.key: (width - e.value.$1 * size / ref) / e.value.$2,
      }, indopak ? 0 : size * 0.15);
    }();
  }

  static double _width(String text, String family, double size, {double wordSpacing = 0}) {
    final tp = TextPainter(
      text: TextSpan(
        text: text,
        style: TextStyle(fontFamily: family, fontSize: size, letterSpacing: 0, wordSpacing: wordSpacing),
      ),
      textDirection: TextDirection.rtl,
      maxLines: 1,
    )..layout();
    final w = tp.width;
    tp.dispose();
    return w;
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
    this.onSurah,
  });
  final PageData data;
  final List<String> basmala;
  final List<Surah> surahs;
  final String? selected;
  final Map<String, TapGestureRecognizer> taps;
  final void Function(int surah)? onSurah;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, box) {
        final lineHeight = box.maxHeight / linesPerPage;
        final layout = PageLayout.of(data, box.maxWidth, lineHeight);
        final pal = Palette.of(context);
        final style = TextStyle(
          fontFamily: PageFonts.family(data.edition, data.page),
          fontSize: layout.fontSize,
          color: pal.ink,
          height: 1.0,
          // Not the theme's letter spacing: lines are measured without it, and any letter spacing turns off
          // the IndoPak font's contextual forms, which draw the circle around an ayah number.
          letterSpacing: 0,
        );
        // Pages 1 and 2 (8 lines in the Madinah mushaf, 7 in the IndoPak), and the IndoPak last page: centred.
        final short = data.lines.length < linesPerPage;
        return Column(
          mainAxisAlignment: short ? MainAxisAlignment.center : MainAxisAlignment.start,
          children: [
            for (final l in data.lines)
              SizedBox(
                key: ValueKey('line_${data.page}_${l.line}'),
                height: lineHeight,
                width: double.infinity,
                child: _line(l, style, layout, pal, box.maxWidth),
              ),
          ],
        );
      },
    );
  }

  Widget _line(PageLine line, TextStyle style, PageLayout layout, Palette pal, double width) {
    final size = layout.fontSize;
    switch (line.type) {
      case 'surah_name':
        final s = surahs[line.surah! - 1];
        final band = Padding(
          padding: EdgeInsets.symmetric(vertical: size * 0.06),
          child: SurahHeaderBand(s.id, s.nameAr),
        );
        final open = onSurah;
        return open == null
            ? band
            : GestureDetector(
                key: ValueKey('surah_band_${s.id}'),
                behavior: HitTestBehavior.opaque,
                onTap: () => open(s.id),
                child: Semantics(button: true, child: band),
              );
      case 'basmallah':
        return Center(
          child: Text(
            basmala.join(' '),
            style: style.copyWith(fontFamily: PageFonts.family(data.edition, 1), wordSpacing: size * 0.15),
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
        // A justified line is laid out in a box wider than the page, right-aligned to the page edge, and
        // allowed to wrap (it never needs to). With softWrap off the text is laid out at infinite width,
        // where negative word spacing makes the text engine drop the line's last word onto a hidden second
        // line (seen on the phone: page 3 line 7 lost its last word).
        final room = justified ? width * 1.5 : null;
        return OverflowBox(
          maxHeight: double.infinity,
          minWidth: room,
          maxWidth: room,
          alignment: justified ? Alignment.centerRight : Alignment.center,
          child: Text.rich(
            TextSpan(children: spans),
            style: style.copyWith(wordSpacing: justified ? layout.wordSpacing[line.line] : layout.plainSpacing),
            textAlign: justified ? TextAlign.right : TextAlign.center,
            textDirection: TextDirection.rtl,
            maxLines: 1,
            softWrap: justified,
          ),
        );
    }
  }
}
