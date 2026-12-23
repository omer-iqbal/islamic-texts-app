import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'dictionary.dart';
import 'lane_html.dart';
import 'lookup.dart';
import 'perf.dart';
import 'lisan.dart';
import 'pinch.dart';
import 'salmone.dart';
import 'settings.dart';
import 'shamela_dict.dart';
import 'study/entry.dart';

/// Word screen (plan section 2): the word, its segments with root, lemma and
/// part of speech (QAC; for a hadith word, h02's analysis), then its own entry in
/// Salmone (script 09), the Lane passage that explains it (scripts 07 and h02) and
/// the Lisan entries of its roots (d03), and al-Mufradat's and al-Nihaya's (d12, d22: opened where the author
/// quotes this verse or hadith), each with the root's whole entry one tap away. Swipe for the next or previous
/// word of the verse or hadith. X returns to the screen it was opened from.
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
    return PinchTextSize(
      child: Scaffold(
        appBar: AppBar(
          automaticallyImplyLeading: false,
          title: Text(
            // a hadith word's key (bukhari:1#48) means little to a reader: the hadith is one
            // screen back, so the title gives the word's place in it
            isLookupWord(keys[_current])
                ? (keys.length == 1 ? 'Looked up' : 'Reading ${_current + 1} / ${keys.length}')
                : isHadithWord(keys[_current])
                ? 'Word ${_current + 1} / ${keys.length}'
                : '${keys[_current]}   ${_current + 1} / ${keys.length}',
            textDirection: TextDirection.ltr,
          ),
          actions: [
            // a looked-up word has no place in a text to list it by
            if (!isLookupWord(keys[_current]))
              UnfamiliarButton(key: ValueKey('unfamiliar_${keys[_current]}'), wordKey: keys[_current]),
            textSizeAction(context),
            ...closeAction(context),
          ],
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
  List<LanePassage>? _lane;
  List<SalmonePassage>? _salmone;
  Map<String, List<(String, String)>>? _lisan;
  Map<String, LisanPlace> _lisanPlaces = const {};
  final Map<String, Map<String, List<(String, String)>>> _shamela = {}; // by book, then root key
  final Map<String, List<(String, int)>> _quotes = {}; // by book: where it quotes this verse or hadith

  @override
  void initState() {
    super.initState();
    widget.content.word(widget.wordKey).then((d) {
      if (!mounted) return;
      setState(() => _data = d);
      if (widget.tapped != null) Perf.afterFrame('word_open', widget.tapped!);
      widget.content.lane().then((db) => salmonePassages(db, d.segments)).then((p) {
        if (mounted) setState(() => _salmone = p);
      });
      widget.content.lane().then((db) => lisanHeads(db, [for (final r in _roots(d)) r.$1])).then((e) {
        if (mounted) setState(() => _lisan = e);
      });
      widget.content.lane().then((db) => lisanPlaces(db, _lemmas(d).entries.map((e) => (e.key, e.value)))).then((p) {
        if (mounted) setState(() => _lisanPlaces = p);
      });
      for (final book in const [mufradat, nihaya]) {
        widget.content.lane().then((db) async {
          final heads = await shamelaHeads(db, book, [for (final r in _roots(d)) r.$1]);
          final quotes = await shamelaQuotes(db, book, widget.wordKey);
          if (mounted) {
            setState(() {
              _shamela[book.id] = heads;
              _quotes[book.id] = quotes;
            });
          }
        });
      }
      final sw = Stopwatch()..start();
      widget.content.wordPassages(widget.wordKey).then((p) {
        if (!mounted) return;
        setState(() => _lane = p);
        Perf.afterFrame('word_lane_shown', sw);
      });
    });
  }

  @override
  Widget build(BuildContext context) {
    final d = _data;
    final theme = Theme.of(context).textTheme;
    final pal = Palette.of(context);
    final accent = pal.accent;
    final size = Settings.of(context);
    final ar = size.arabicScale;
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
                      child: Text(
                        d.text,
                        style: TextStyle(fontFamily: 'Hafs', fontSize: 44 * ar, height: 1.6),
                      ),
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
                              Text(
                                s.formAr,
                                style: TextStyle(fontFamily: 'Hafs', fontSize: size.arabicSize, height: 1.4),
                              ),
                              const SizedBox(width: 16),
                              Expanded(
                                child: Directionality(
                                  textDirection: TextDirection.ltr,
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(_segmentTitle(s), style: theme.titleSmall),
                                      if (s.rootAr != null) _pair('Root', s.rootAr!, ar),
                                      if (s.lemmaAr != null) _pair('Lemma', s.lemmaAr!, ar),
                                      if (s.features.isNotEmpty)
                                        Text(s.features.join(' \u00B7 '), style: theme.bodySmall),
                                    ],
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    if (d.note != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(
                          d.note!,
                          key: const ValueKey('analysis_note'),
                          textDirection: TextDirection.ltr,
                          style: theme.bodySmall,
                        ),
                      ),
                    // the dictionaries in the reader's order (Settings: Dictionaries)
                    for (final dictionary in size.dictionaryOrder) ...[
                      const SizedBox(height: 12),
                      ...switch (dictionary) {
                        'salmone' => [
                          SalmoneWordSection(
                            passages: _salmone,
                            roots: [for (final r in _roots(d)) (r.$1, r.$2)],
                            onFullEntry: (bw, ar) => _openDictionary(bw, ar, DictionaryTab.salmone),
                          ),
                        ],
                        'lane' => [
                          Text("Lane's Lexicon", textDirection: TextDirection.ltr, style: theme.titleMedium),
                          const SizedBox(height: 4),
                          if (_lane == null)
                            const Text('Loading...', textDirection: TextDirection.ltr)
                          else if (d.roots.isEmpty)
                            Text('This word has no root.', textDirection: TextDirection.ltr, style: theme.bodySmall)
                          else if (_lane!.isEmpty)
                            Text(
                              'No passage for this exact word; see the full entry.',
                              textDirection: TextDirection.ltr,
                              style: theme.bodySmall,
                            ),
                          if (_lane != null)
                            for (final p in _lane!) ...[
                              Padding(
                                padding: const EdgeInsets.only(top: 8, bottom: 2),
                                child: p.isCopy
                                    ? Text.rich(
                                        _copyCaption(p, theme.labelMedium?.copyWith(color: accent)),
                                        key: ValueKey('copied_${p.id}'),
                                        textDirection: TextDirection.ltr,
                                      )
                                    : Text(
                                        'Lane ${p.page ?? ''}${_note(p)}',
                                        textDirection: TextDirection.ltr,
                                        style: theme.labelMedium?.copyWith(color: accent),
                                      ),
                              ),
                              Text.rich(
                                laneSpan(
                                  p.html,
                                  TextStyle(fontSize: 15 * size.englishScale, height: 1.45, color: pal.ink),
                                  labelColor: accent,
                                  fromSense: p.sense,
                                ),
                                textDirection: TextDirection.ltr,
                              ),
                            ],
                          if (_lane != null)
                            for (final r in _roots(d))
                              Align(
                                alignment: AlignmentDirectional.centerEnd,
                                child: FullEntryButton(
                                  key: ValueKey('full_entry_${r.$1}'),
                                  rootAr: r.$2,
                                  onPressed: () => _openDictionary(r.$1, r.$2, DictionaryTab.lane),
                                ),
                              ),
                        ],
                        'mufradat' || 'nihaya' => [
                          for (final book in const [mufradat, nihaya])
                            if (book.id == dictionary)
                              ShamelaWordSection(
                                key: ValueKey('${book.id}_section'),
                                book: book,
                                entries: _shamela[book.id],
                                quotes: _quotes[book.id] ?? const [],
                                roots: [for (final r in _roots(d)) (r.$1, r.$2)],
                                onFullEntry: (bw, ar) => _openDictionary(
                                  bw,
                                  ar,
                                  book.id == 'mufradat' ? DictionaryTab.mufradat : DictionaryTab.nihaya,
                                ),
                              ),
                        ],
                        _ => [
                          LisanWordSection(
                            entries: _lisan,
                            places: _lisanPlaces,
                            roots: [for (final r in _roots(d)) (r.$1, r.$2)],
                            onFullEntry: (bw, ar) => _openDictionary(bw, ar, DictionaryTab.lisan),
                          ),
                        ],
                      },
                    ],
                  ],
                ),
              ),
              const SliverToBoxAdapter(child: SizedBox(height: 32)),
            ],
          );
  }

  static Iterable<(String, String, String, bool)> _roots(WordData d) =>
      d.roots.where((r) => r.$3 == 'QAC' || r.$3 == 'analyser');

  /// The lemma of the word's stem for each root key.
  static Map<String, String> _lemmas(WordData d) => {
    for (final s in d.segments)
      if (s.type == 'STEM' && s.rootBw != null && (s.lemmaAr ?? '').isNotEmpty) s.rootBw!: s.lemmaAr!,
  };

  /// The dictionary screen for a root, at [tab]; its Lisan tab opens where Lisan explains the word, or
  /// marks where the word occurs.
  void _openDictionary(String rootBw, String rootAr, DictionaryTab tab) => Navigator.of(context).push(
    SlideFromRight(
      (_) => DictionaryScreen(
        content: widget.content,
        rootBw: rootBw,
        rootAr: rootAr,
        marked: {
          for (final p in _lane ?? const <LanePassage>[])
            if (!p.isCopy) p.id,
        },
        markedSalmone: {for (final p in _salmone ?? const <SalmonePassage>[]) p.id},
        tab: tab,
        lisanFocus: LisanFocus(place: _lisanPlaces[rootBw], lemma: _data == null ? null : _lemmas(_data!)[rootBw]),
        mufradatFocus: _shamelaFocus(mufradat, rootBw),
        nihayaFocus: _shamelaFocus(nihaya, rootBw),
      ),
    ),
  );

  /// al-Mufradat's or al-Nihaya's tab: at the author's quotation of this verse or hadith, or else the word's
  /// occurrences marked.
  LisanFocus _shamelaFocus(ShamelaBook book, String rootBw) => LisanFocus(
    quote: quoteFor(book, _shamela[book.id]?[rootBw] ?? const [], _quotes[book.id] ?? const []),
    lemma: _data == null ? null : _lemmas(_data!)[rootBw],
  );

  /// How the passage was found, when it is a weaker match.
  static String _note(LanePassage p) => p.sense != null
      ? '  \u00B7  from its sense ${p.sense}; the full entry has the whole passage'
      : p.lettersOnly
      ? '  \u00B7  matched by its letters only; the vowels differ'
      : p.mentionOnly
      ? '  \u00B7  Lane gives this word no passage of its own; it is mentioned here'
      : p.listedIn
      ? '  \u00B7  Lane gives this form (a plural, say) inside this passage'
      : '';

  /// "Copied from Lane 1234: the passage above says "see the next paragraph"."
  static TextSpan _copyCaption(LanePassage p, TextStyle? style) {
    final arabic = (style ?? const TextStyle()).copyWith(
      fontFamily: 'Hafs',
      fontFamilyFallback: const [arabicFallback],
      fontSize: 17,
    );
    final other = p.refKind!.endsWith('_art');
    final List<InlineSpan> what = switch (p.refKind!) {
      'next' => [const TextSpan(text: 'the next paragraph')],
      'previous' => [const TextSpan(text: 'the preceding paragraph')],
      'form' || 'form_art' => [TextSpan(text: '${p.refLabel}  (verb form ${p.refLabel})')],
      _ => [TextSpan(text: '\u2009${p.refLabel}\u2009', style: arabic)],
    };
    return TextSpan(
      style: style,
      children: [
        TextSpan(text: 'Copied from Lane ${p.page ?? ''}: the passage above says \u201Csee '),
        ...what,
        if (other) ...[const TextSpan(text: ' in art. '), TextSpan(text: p.rootAr, style: arabic)],
        const TextSpan(text: '\u201D'),
      ],
    );
  }

  Widget _pair(String label, String arabic, double scale) => Padding(
    padding: const EdgeInsets.only(top: 2),
    child: Row(
      children: [
        SizedBox(width: 56, child: Text(label)),
        Text(
          arabic,
          textDirection: TextDirection.rtl,
          style: TextStyle(fontFamily: 'Hafs', fontSize: 20 * scale),
        ),
      ],
    ),
  );
}

/// "Determiner prefix ("the")", not "determiner prefix ("the") (prefix)": QAC's labels
/// start lower case for some parts of speech and a few already name the segment type.
String _segmentTitle(Segment s) {
  final label = s.posLabel.isEmpty ? s.posLabel : s.posLabel[0].toUpperCase() + s.posLabel.substring(1);
  final type = s.type.toLowerCase();
  return label.toLowerCase().contains(type) ? label : '$label ($type)';
}
