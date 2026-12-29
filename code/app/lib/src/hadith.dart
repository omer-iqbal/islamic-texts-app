import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app.dart';
import 'commentary.dart';
import 'content.dart';
import 'edits/hadith_text.dart';
import 'edits/label.dart';
import 'edits/overlay.dart';
import 'edits/own.dart';
import 'hadith_chapter.dart';
import 'hadith_editor_notes.dart';
import 'hadith_index.dart';
import 'hadith_note.dart';
import 'hadith_shown.dart';
import 'lookup.dart';
import 'page_bar.dart';
import 'pinch.dart';
import 'settings.dart';
import 'word.dart';

/// [text] in the Hafs font, except the Arabic comma, semicolon and question mark,
/// which Hafs lacks (it draws a dotted circle): those in the default font. A span that names its own
/// font loses the theme's backup font (the engine replaces the whole list), so it names that too.
const hafs = TextStyle(fontFamily: 'Hafs', fontFamilyFallback: [arabicFallback]);

TextSpan hafsSpan(String text, TextStyle style) {
  final out = <TextSpan>[];
  for (final m in RegExp(r'[\u060C\u061B\u061F]+|[^\u060C\u061B\u061F]+').allMatches(text)) {
    final t = m[0]!;
    final punct = RegExp(r'^[\u060C\u061B\u061F]').hasMatch(t);
    out.add(TextSpan(text: t, style: punct ? null : hafs));
  }
  return TextSpan(style: style, children: out);
}

/// Whether a hadith's reference [value] is shown in its list of numbers: not when every number in it
/// is 0, as in sunnah.com's "0:0" for a hadith it gives no book and number (424 hadith; the user,
/// 2026-12-23). The stored reference stays as the source has it.
bool hadithRefShown(String value) => !RegExp(r'^[0:.\s]+$').hasMatch(value);

/// A hadith collection: its books (kitab) in the order of the print. A book
/// opens the hadith view at its first hadith; its arrow lists its chapters (baab),
/// each opening the book at the chapter's first hadith.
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

  Future<void> _open(HadithBook b, int index) async {
    final keys = await widget.content.hadithKeys(widget.collection.id, b.bookNo);
    if (!mounted || keys.isEmpty) return;
    await Navigator.of(context).push(
      SlideFromRight(
        (_) => HadithScreen(
          content: widget.content,
          collection: widget.collection,
          book: b,
          keys: keys,
          index: index.clamp(0, keys.length - 1),
        ),
      ),
    );
  }

  Future<void> _openChapter(HadithBook b, HadithChapter ch) async {
    final name = widget.collection.nameEn.replaceFirst('Sahih ', '');
    await Navigator.of(context).push(
      SlideFromRight(
        (_) => HadithChapterScreen(
          title: ch.number != null && ch.number!.isNotEmpty ? '$name \u00B7 Baab ${ch.number}' : name,
          load: () => widget.content.hadithChapterText(widget.collection.id, ch.chapterNo),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final books = _books;
    return Scaffold(
      appBar: PageBar(title: Text(widget.collection.nameEn, textDirection: TextDirection.ltr)),
      body: _error != null
          ? Center(child: Text('Could not open the hadith database:\n$_error', textDirection: TextDirection.ltr))
          : books == null
          ? const Center(child: CircularProgressIndicator())
          // the note on the digital text is on each hadith's page, not here (the user, 2026-12-27)
          : BookIndex(
              books: books,
              chapters: (b) => widget.content.hadithChapters(widget.collection.id, b.bookNo),
              onOpen: _open,
              onOpenChapter: _openChapter,
            ),
    );
  }
}

/// Opens the hadith [key] in its book, as the collection's list does.
Future<void> openHadith(BuildContext context, Content content, HadithCollection collection, String key) async {
  final r = await (await content.hadith())!.rawQuery('SELECT book_no FROM hadith WHERE key = ?', [key]);
  if (r.isEmpty) return;
  final no = r.first['book_no'] as int;
  final keys = await content.hadithKeys(collection.id, no);
  if (!context.mounted) return;
  await Navigator.of(context).push(
    SlideFromRight(
      (_) => HadithScreen(
        content: content,
        collection: collection,
        book: HadithBook(no, null, '', null, keys.length, null, null),
        keys: keys,
        index: keys.indexOf(key),
      ),
    ),
  );
}

/// One hadith per screen; swipe for the next or previous hadith of the book.
/// The chain of narrators (isnad) is lighter than the text (matn); every word
/// opens the Word page. In order (the user, 2026-12-27): the chapter (baab), the Arabic, the English and the
/// reader's own, the print and the commentaries; then what is said about the text (the note on the digital
/// text, the vowels' source, a corrected number) and every number the hadith has.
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

/// The reader's choice to hide the vowels (kept between runs), a reading aid (the user, 2026-12-25): a hadith
/// shows with its vowels by default (a text from Shamela's copy has them in it); hidden, each word shows
/// without its marks, or as the print's own form where the text has one beside the sources' vowels.
const hadithHideVowelsKey = 'hadith_hide_vowels';

class _HadithScreenState extends State<HadithScreen> {
  late final PageController _controller = PageController(initialPage: widget.index);
  late int _current = widget.index;
  final Map<String, String> _numbers = {};
  bool _vowels = true;

  @override
  void initState() {
    super.initState();
    SharedPreferences.getInstance().then((p) {
      final on = !(p.getBool(hadithHideVowelsKey) ?? false);
      if (mounted && on != _vowels) setState(() => _vowels = on);
    });
  }

  Future<void> _toggleVowels() async {
    setState(() => _vowels = !_vowels);
    await (await SharedPreferences.getInstance()).setBool(hadithHideVowelsKey, !_vowels);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final keys = widget.keys;
    final number = _numbers[keys[_current]] ?? '';
    final name = widget.collection.nameEn.replaceFirst('Sahih ', '');
    // ha with a fatha: in the theme's accent while the vowels are shown
    const vowelsIcon = TextStyle(fontFamily: 'Hafs', fontSize: 22);
    // The letter hangs below its line's middle: raised to stand level with the other buttons (the user, 2026-12-26).
    const vowelsRaised = EdgeInsets.only(bottom: 8);
    return PinchTextSize(
      child: Scaffold(
        appBar: PageBar(
          // Shrunk to fit on one line rather than cut: a long number and place ("al-Bukhari 1543 · 31 / 255")
          // beside the three buttons is wider than a phone.
          title: FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              '${number.isEmpty ? name : '$name $number'}  \u00B7  ${_current + 1} / ${keys.length}',
              textDirection: TextDirection.ltr,
            ),
          ),
          actions: [
            IconButton(
              key: const ValueKey('hadith_vowels'),
              tooltip: _vowels ? 'Hide vowels' : 'Show vowels',
              isSelected: _vowels,
              onPressed: _toggleVowels,
              icon: const Padding(
                padding: vowelsRaised,
                child: Text('\u062D\u064E', style: vowelsIcon),
              ),
              selectedIcon: Padding(
                padding: vowelsRaised,
                child: Text('\u062D\u064E', style: vowelsIcon.copyWith(color: Theme.of(context).colorScheme.primary)),
              ),
            ),
            textSizeAction(context),
          ],
        ),
        body: PageView.builder(
          key: const ValueKey('hadiths'),
          controller: _controller,
          itemCount: keys.length,
          onPageChanged: (i) => setState(() => _current = i),
          itemBuilder: (context, i) => _HadithBody(
            key: ValueKey('hadith_${keys[i]}'),
            content: widget.content,
            name: widget.collection.nameEn.replaceFirst('Sahih ', ''),
            hadithKey: keys[i],
            vowels: _vowels,
            onLoaded: (d) {
              if (_numbers[d.key] != d.number && mounted) setState(() => _numbers[d.key] = d.number);
            },
          ),
        ),
      ),
    );
  }
}

class _HadithBody extends StatefulWidget {
  const _HadithBody({
    super.key,
    required this.content,
    required this.name,
    required this.hadithKey,
    required this.onLoaded,
    this.vowels = true,
  });
  final Content content;

  /// Show the words with their vowels; off, without (the reader's hide-vowels aid).
  final bool vowels;

  /// The collection's name, for the reader's own translation: 'Bukhari'.
  final String name;
  final String hadithKey;
  final void Function(HadithData) onLoaded;

  @override
  State<_HadithBody> createState() => _HadithBodyState();
}

class _HadithBodyState extends State<_HadithBody> {
  HadithData? _data;
  Set<int> _paragraphs = const {};

  /// The Arabic as it is corrected and verified (null: not loaded, or a build that does not name its print).
  HadithArabic? _arabic;
  final Edits _edits = Edits.current;

  /// The reader's waiting correction over the stored words, for the text it was made from.
  (String, CorrectedHadith)? _corrected;

  CorrectedHadith? _correction(HadithData d) {
    final a = _arabic;
    final text = a == null ? null : _edits.waitingAt(hadithTextKind, a.editionId, d.key)?.text;
    if (text == null) return null;
    if (_corrected?.$1 != text) _corrected = (text, correctedHadith(text, d.words));
    return _corrected!.$2;
  }

  void _edited() {
    if (mounted) setState(() {});
  }

  Future<void> _loadArabic() async {
    final h = await widget.content.hadith();
    if (h == null) return;
    await _edits.openHadith(h);
    final a = await loadHadithArabic(h, widget.hadithKey);
    if (mounted && a != null) setState(() => _arabic = a);
  }

  @override
  void dispose() {
    _edits.removeListener(_edited);
    super.dispose();
  }

  static const _schemeNames = {
    'print_number': 'Number in the print',
    'print_number_copy': "Number in Shamela's copy",
    'abd_al_baqi': "'Abd al-Baqi",
    'abd_al_baqi_copy': "'Abd al-Baqi in Shamela's copy",
    'print_vol_page': 'Print volume:page',
    'printed_with': 'Printed with',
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
    _edits.addListener(_edited);
    _loadArabic();
    // where the print starts a new line in the hadith (Tirmidhi's gradings, issue 78)
    _paragraphStarts().then((s) {
      if (mounted && s.isNotEmpty) setState(() => _paragraphs = s);
    });
  }

  Future<Set<int>> _paragraphStarts() async {
    final h = await widget.content.hadith();
    return h == null ? <int>{} : hadithParagraphStarts(h, widget.hadithKey);
  }

  /// Arabic text as the reader has chosen: with its vowels, or without them.
  String _shown(String s) => widget.vowels ? s : withoutVowels(s);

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
    final isnad = isnadColour(context);
    // schemes in a fixed order, values of one scheme joined
    final arabic = _arabic, correction = _correction(d);
    final refs = <String, List<String>>{};
    for (final r in d.refs) {
      if (!hadithRefShown(r.$2)) continue;
      final page = r.$1 == 'print_vol_page' && arabic != null
          ? _edits.pageAt(arabic.editionId, d.key, r.$2) ?? r.$2
          : r.$2;
      refs.putIfAbsent(r.$1, () => []).add(page);
    }
    final words = correction?.words ?? d.words;
    return EdgeTaps(
      child: ListView(
        key: const ValueKey('hadith'),
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
        children: [
          if (d.chapterTitle.isNotEmpty)
            Text.rich(
              // the footnote marks it cites drawn raised, their notes in the editors' notes (issue 127)
              headingSpan(
                _shown(d.chapterTitle),
                d.chapterMarks,
                TextStyle(fontSize: size.arabicSize * 0.75, height: 1.6, color: pal.accent),
              ),
              key: const ValueKey('chapter_title'),
            ),
          // a heading the print gives only in its notes (issue 98)
          if (d.chapterTitle.isEmpty && d.chapterMargin.isNotEmpty) ...[
            Text(
              "Heading the print gives only in its notes (the OpenITI copy's words):",
              key: const ValueKey('chapter_margin_label'),
              textDirection: TextDirection.ltr,
              style: theme.bodySmall?.copyWith(color: pal.accent),
            ),
            Text.rich(
              hafsSpan(_shown(d.chapterMargin), TextStyle(fontSize: size.arabicSize * 0.7, height: 1.6, color: isnad)),
              key: const ValueKey('chapter_margin'),
            ),
          ],
          if (d.firstInChapter && d.chapterIntro.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Text.rich(
                hafsSpan(_shown(d.chapterIntro), TextStyle(fontSize: size.arabicSize * 0.7, height: 1.7, color: isnad)),
              ),
            ),
          if (d.chapterTitle.isNotEmpty || d.chapterMargin.isNotEmpty) const Divider(height: 20),
          // where it is in the print, whether it is verified, and the menu to correct and verify it (2026-12-28)
          if (arabic != null)
            PassageHeader(
              key: ValueKey('hadith_arabic_${d.key}'),
              passage: Passage(
                kind: hadithTextKind,
                editionId: arabic.editionId,
                surah: 0,
                ayah: 0,
                place: d.key,
                text: _edits.waitingAt(hadithTextKind, arabic.editionId, d.key)?.shown ?? arabic.text,
                title: '${widget.name} ${d.number}'.trim(),
                rtl: true,
                print: arabic.print,
                page: arabic.page,
              ),
              label: Text(
                'Arabic',
                textDirection: TextDirection.ltr,
                style: theme.labelMedium?.copyWith(color: pal.accent),
              ),
            ),
          // the copy's marks and numbers hidden when the reader chose so (issue 104); positions unchanged; a new
          // paragraph where the print starts a new line (issue 78)
          for (final (n, para) in hadithParagraphs(
            size.hidePrintMarks ? withoutPrintMarks(words) : words,
            correction?.starts ?? _paragraphs,
          ).indexed)
            Padding(
              key: n == 0 ? null : ValueKey('hadith_paragraph_$n'),
              padding: EdgeInsets.only(top: n == 0 ? 0 : 6),
              child: Wrap(
                spacing: 7,
                runSpacing: 4,
                children: [
                  for (final (i, w) in para)
                    InkWell(
                      key: ValueKey('hw_${d.key}#${w.position}'),
                      borderRadius: BorderRadius.circular(6),
                      // a word the reader wrote anew has no analysis yet: looked up by its form
                      onTap: () => switch (correction == null ? i : correction.stored[i]) {
                        final stored? => _openWord(d, stored),
                        null => lookupIn(widget.content)(context, w.text),
                      },
                      // Punctuation in the default font: Hafs has no Arabic comma (it draws a dotted circle).
                      child: Text.rich(
                        TextSpan(
                          style: TextStyle(
                            fontSize: size.arabicSize * 0.85,
                            height: 1.8,
                            color: w.isIsnad ? isnad : pal.ink,
                          ),
                          children: [
                            if (w.pre.isNotEmpty)
                              TextSpan(
                                text: w.pre,
                                style: TextStyle(fontSize: size.arabicSize * 0.6),
                              ),
                            TextSpan(
                              text: widget.vowels || w.printed != w.text
                                  ? w.shown(vowels: widget.vowels)
                                  : _shown(w.text),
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
            ),
          // a number the print gives with another hadith's, with no text of its own (Bukhari 1544, 6907)
          if (d.words.isEmpty)
            Text(
              refs['printed_with'] != null
                  ? 'The print gives this number with ${refs['printed_with']!.join(', ')}, and no text of its own.'
                  : 'The print gives no text for this number.',
              key: const ValueKey('hadith_no_text'),
              textDirection: TextDirection.ltr,
              style: theme.bodyMedium?.copyWith(color: pal.accent),
            ),
          const Divider(height: 32),
          Directionality(
            textDirection: TextDirection.ltr,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final (i, e) in d.english.indexed) ...[
                  Text(
                    '${e.translator} · sunnah.com ${e.sunnahNumber}',
                    style: theme.labelMedium?.copyWith(color: pal.accent),
                  ),
                  if (e.doubtful)
                    Padding(
                      key: ValueKey('english_doubtful_$i'),
                      padding: const EdgeInsets.only(top: 2),
                      child: Row(
                        children: [
                          Icon(Icons.help_outline, size: 14, color: pal.accent),
                          const SizedBox(width: 4),
                          Expanded(
                            child: Text(
                              e.same == null
                                  ? 'May not be this hadith: its source has no Arabic to compare.'
                                  : 'May not be this hadith: less than half of its Arabic is the same.',
                              style: theme.bodySmall,
                            ),
                          ),
                        ],
                      ),
                    ),
                  const SizedBox(height: 4),
                  Text(e.shown, style: TextStyle(fontSize: 16 * size.englishScale, height: 1.5)),
                  const SizedBox(height: 18),
                ],
                if (d.english.isEmpty)
                  Text('No English translation is matched to this hadith.', style: theme.bodySmall),
                if (d.english.isEmpty) const SizedBox(height: 18),
                OwnSection(
                  key: ValueKey('own_${d.key}'),
                  at: OwnPlace.hadith(d.key),
                  title: '${widget.name} ${d.number}',
                  db: widget.content.db,
                  load: (id) async => loadOwnHadith((await widget.content.hadith())!, widget.content.db, id, d.key),
                ),
                // the editors' notes the hadith cites (Musnad Ahmad's footnotes, al-Darimi's grading; issue 100)
                EditorNotesSection(
                  key: ValueKey('editor_notes_${d.key}'),
                  db: widget.content.hadith(),
                  hadithKey: d.key,
                  collection: d.collection,
                  vowels: widget.vowels,
                ),
                // the print's page, then the commentaries
                CommentarySection(
                  key: ValueKey('commentary_${d.key}'),
                  db: widget.content.commentary(),
                  hadith: widget.content.hadith(),
                  hadithKey: d.key,
                  firstInChapter: d.firstInChapter,
                  onWord: lookupIn(widget.content),
                ),
                // what is said about the text, then its numbers, at the bottom (the user, 2026-12-27)
                HadithTextNote(collection: d.collection, padding: const EdgeInsets.only(bottom: 4)),
                if (widget.vowels && d.words.any((w) => w.printed != w.text))
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text(
                      'Vowels from Sanadset and sunnah.com, not from the print.',
                      key: const ValueKey('vowels_note'),
                      style: theme.bodySmall?.copyWith(color: pal.accent),
                    ),
                  ),
                // the header's number corrected: how, and what the copy has there (issue 97)
                if (d.numberNote.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text(
                      d.numberNote,
                      key: const ValueKey('hadith_number_note'),
                      style: theme.bodySmall?.copyWith(color: pal.accent),
                    ),
                  ),
                // a key that is not the print's number: N-2, the print's N given twice (issue 78)
                if (keyNote(d.key).isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text(
                      keyNote(d.key),
                      key: const ValueKey('hadith_key_note'),
                      style: theme.bodySmall?.copyWith(color: pal.accent),
                    ),
                  ),
                const SizedBox(height: 8),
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
              ],
            ),
          ),
        ],
      ),
    );
  }
}
