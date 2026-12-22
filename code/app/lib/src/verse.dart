import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'arabic.dart';
import 'content.dart';
import 'edits/label.dart';
import 'edits/overlay.dart';
import 'edits/own.dart';
import 'lookup.dart';
import 'mushaf_choice/edition.dart';
import 'notes/note_text.dart';
import 'notes/translation_choice.dart';
import 'perf.dart';
import 'pinch.dart';
import 'settings.dart';
import 'tafsir.dart';
import 'urdu.dart';
import 'word.dart';
import 'words/word_tags.dart';

/// Verse screen (plan section 2): the verse in Arabic, each word tappable,
/// then the translations chosen for this screen, whose note markers open the
/// notes. Swipe for the next or previous verse (the next
/// comes from the left, as pages do). X closes back to the page. The Arabic
/// is in the script of [edition] (default: the reader's mushaf).
class VerseScreen extends StatefulWidget {
  const VerseScreen({
    super.key,
    required this.content,
    required this.surah,
    required this.ayah,
    this.tapped,
    this.band,
    this.onAyah,
    this.edition,
  });
  final Content content;
  final int surah, ayah;
  final MushafEdition? edition;
  final Stopwatch? tapped; // started when the verse was tapped, for the 200 ms criterion

  /// A band above the verse for the ayah on screen (the Contextual view's unit band).
  final Widget Function(BuildContext context, int surah, int ayah)? band;

  /// Told of each ayah swiped to.
  final void Function(int surah, int ayah)? onAyah;

  @override
  State<VerseScreen> createState() => _VerseScreenState();
}

/// Position of an ayah in the whole Quran (0..6235) and back.
class AyahIndex {
  AyahIndex(List<Surah> surahs) {
    var n = 0;
    for (final s in surahs) {
      _start.add(n);
      n += s.ayahCount;
    }
    count = n;
  }
  final List<int> _start = [];
  late final int count;

  int of(int surah, int ayah) => _start[surah - 1] + ayah - 1;

  (int, int) at(int index) {
    var s = _start.length;
    while (_start[s - 1] > index) {
      s--;
    }
    return (s, index - _start[s - 1] + 1);
  }
}

class _VerseScreenState extends State<VerseScreen> {
  late final AyahIndex _index = AyahIndex(widget.content.surahs);
  late final PageController _controller = PageController(initialPage: _index.of(widget.surah, widget.ayah));
  late (int, int) _current = (widget.surah, widget.ayah);

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final (surah, ayah) = _current;
    final s = widget.content.surahs[surah - 1];
    return PinchTextSize(
      child: Scaffold(
        appBar: AppBar(
          automaticallyImplyLeading: false,
          title: Text('${s.nameLatin} $surah:$ayah', textDirection: TextDirection.ltr),
          actions: [verseTranslationsAction(context, widget.content), textSizeAction(context), ...closeAction(context)],
        ),
        body: Column(
          children: [
            if (widget.band != null) widget.band!(context, surah, ayah),
            Expanded(child: _pages()),
          ],
        ),
      ),
    );
  }

  Widget _pages() => PageView.builder(
    key: const ValueKey('verses'),
    controller: _controller,
    itemCount: _index.count,
    onPageChanged: (i) {
      setState(() => _current = _index.at(i));
      widget.onAyah?.call(_current.$1, _current.$2);
    },
    itemBuilder: (context, i) {
      final (su, ay) = _index.at(i);
      final first = su == widget.surah && ay == widget.ayah;
      return _VerseBody(
        key: ValueKey('verse_$su:$ay'),
        content: widget.content,
        surah: su,
        ayah: ay,
        edition: widget.edition,
        tapped: first ? widget.tapped : null,
      );
    },
  );
}

class _VerseBody extends StatefulWidget {
  const _VerseBody({
    super.key,
    required this.content,
    required this.surah,
    required this.ayah,
    this.edition,
    this.tapped,
  });
  final Content content;
  final int surah, ayah;
  final MushafEdition? edition;
  final Stopwatch? tapped;

  @override
  State<_VerseBody> createState() => _VerseBodyState();
}

class _VerseBodyState extends State<_VerseBody> {
  VerseData? _data;

  final Edits _edits = Edits.current;

  /// The Arabic words lit up by a tap on a translation's matched words.
  Set<int> _lit = const {};

  @override
  void initState() {
    super.initState();
    _load(first: true);
    _edits.addListener(_load);
  }

  @override
  void dispose() {
    _edits.removeListener(_load);
    super.dispose();
  }

  /// Loads the verse, and again when the reader saves an edit.
  void _load({bool first = false}) {
    widget.content.verse(widget.surah, widget.ayah, widget.edition).then((d) {
      if (!mounted) return;
      setState(() => _data = d);
      if (first && widget.tapped != null) Perf.afterFrame('verse_open', widget.tapped!);
    });
  }

  void _openWord(VerseWord w) {
    final sw = Stopwatch()..start();
    final keys = [
      for (final x in _data!.words)
        if (!x.isEnd) x.key,
    ];
    Navigator.of(context).push(
      SlideFromRight(
        (_) => WordScreen(content: widget.content, wordKeys: keys, index: keys.indexOf(w.key), tapped: sw),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final d = _data;
    if (d == null) return const SizedBox.expand();
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final indopak = d.edition == MushafEdition.indopak;
    // In the reader's order (Settings), not the database's.
    final shown = [for (final id in size.verseTranslations) ...d.translations.where((t) => t.id == id)];
    // The Arabic words matched in a translation shown here, coloured when the reader asks for it,
    // each in its colour for this ayah (from all its translations, so that it stays when one is hidden).
    final matched = size.colourWords ? {for (final t in shown) ...TaggedText.parse(t.text).matched} : const <int>{};
    final brightness = Theme.of(context).brightness;
    final slots = size.colourWords ? wordSlots([for (final t in d.translations) TaggedText.parse(t.text)]) : null;
    Color colourOf(int n) => slotColour(slots?[n] ?? (n - 1) % wordColourCount, brightness);
    // A tap on matched words lights up their Arabic, here and in every translation; again, it turns them off.
    void onWord(WordSpan s) {
      final words = s.positions.toSet();
      setState(() => _lit = _lit.length == words.length && _lit.containsAll(words) ? const {} : words);
    }

    // Each shown translation as a passage, for its menu (and to match words in all of them at once).
    final passages = [
      for (final t in shown)
        Passage(
          kind: translationKind,
          editionId: t.id,
          surah: d.surah,
          ayah: d.ayah,
          text: t.text,
          title: '${d.surah}:${d.ayah} · ${t.translator}',
          rtl: t.rtl,
          urdu: t.language == 'ur',
          arabic: [
            for (final w in d.words)
              if (!w.isEnd) (w.position, w.text),
          ],
          arabicFont: indopak ? 'IndoPak' : 'Hafs',
        ),
    ];
    return ListView(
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
                child: Container(
                  key: _lit.contains(w.position) ? ValueKey('vw_lit_${w.key}') : null,
                  padding: const EdgeInsets.symmetric(horizontal: 2),
                  decoration: _lit.contains(w.position)
                      ? BoxDecoration(
                          color: litBand(matched.contains(w.position) ? colourOf(w.position) : pal.accent, pal.paper),
                          borderRadius: BorderRadius.circular(6),
                        )
                      : null,
                  child: Text(
                    w.text,
                    // IndoPak: as in the ruku view, larger and with no letter spacing (it turns off the font's
                    // contextual forms).
                    style: TextStyle(
                      fontFamily: indopak ? 'IndoPak' : 'Hafs',
                      fontSize: indopak ? size.arabicSize * indoPakScale : size.arabicSize,
                      height: indopak ? indoPakLineHeight : 1.7,
                      letterSpacing: indopak ? 0 : null,
                      color: w.isEnd
                          ? pal.accent
                          : matched.contains(w.position)
                          ? colourOf(w.position)
                          : pal.ink,
                    ),
                  ),
                ),
              ),
          ],
        ),
        const Divider(height: 32),
        for (final (k, t) in shown.indexed) ...[
          PassageHeader(
            passage: passages[k],
            others: [
              for (final (j, o) in passages.indexed)
                if (j != k) o,
            ],
            label: Text(
              t.translator,
              textDirection: TextDirection.ltr,
              style: Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent),
            ),
          ),
          const SizedBox(height: 4),
          TranslationText(
            t.text,
            key: ValueKey('vt_${t.id}'),
            db: widget.content.db,
            editionId: t.id,
            surah: d.surah,
            ayah: d.ayah,
            rtl: t.rtl || t.language == 'ur',
            colourOf: size.colourWords ? colourOf : null,
            lit: _lit,
            onWord: onWord,
            style: t.language == 'ur'
                ? urduStyle(scale: size.englishScale)
                : TextStyle(fontSize: (t.rtl ? 18 : 16) * size.englishScale, height: 1.5),
          ),
          const SizedBox(height: 18),
        ],
        TafsirSection(
          key: ValueKey('tafsir_${d.surah}:${d.ayah}'),
          db: widget.content.tafsir(),
          surah: d.surah,
          ayah: d.ayah,
          onWord: lookupIn(widget.content),
          onAyah: (context, s, a) => Navigator.of(context).push(
            SlideFromRight((_) => VerseScreen(content: widget.content, surah: s, ayah: a, edition: widget.edition)),
          ),
        ),
        OwnSection(
          key: ValueKey('own_${d.surah}:${d.ayah}'),
          at: OwnPlace.quran(d.surah, d.ayah),
          title: '${d.surah}:${d.ayah}',
          db: widget.content.db,
          load: (id) => loadOwnQuran(widget.content.db, id, d.surah, d.ayah),
        ),
        const SizedBox(height: 8),
        Text(
          'Page ${d.page} · ${arabicDigits(d.page)}',
          textDirection: TextDirection.ltr,
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }
}
