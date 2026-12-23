import 'package:flutter/rendering.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'hadith.dart' show hafsSpan;
import 'lookup.dart';
import 'salmone.dart' show FullEntryButton;
import 'settings.dart';

/// Ibn Manzur, Lisan al-'Arab, in the Dar Sadir print (Beirut, 3rd printing, 1414 AH): the edition
/// of scripts d01-d04. The text is stored as the copies have it; this file hides what is not to be
/// read (the print's page markers become page labels, the markup of the copy that fills Shamela's
/// gaps is taken out) and changes nothing else.
const lisanTitle = 'Lis\u0101n al-\u02BFArab';
const lisanCitation =
    'Ibn Man\u1E93\u016Br, Lis\u0101n al-\u02BFArab, 3rd printing (Beirut: D\u0101r \u1E62\u0101dir, 1414 AH). '
    'Digital text: al-Maktaba al-Sh\u0101mila 4, book 1462.';

/// One entry of Lisan al-'Arab linked to a root, with the editors' notes its note marks refer to.
class LisanEntry {
  const LisanEntry(this.place, this.vol, this.page, this.lastVol, this.lastPage, this.copies, this.text, this.notes);
  final String place; // the root as printed, in Buckwalter
  final int vol;
  final int? page, lastVol, lastPage;
  final String copies; // the copies its text comes from: shamela4, jk
  final String text;
  final List<(String page, String note)> notes;

  /// '4:697', '4:697-702' or '4:697-5:3'.
  String get pages {
    final first = '$vol:${page ?? ''}';
    if (lastPage == null || ((lastVol ?? vol) == vol && lastPage == page)) return first;
    return (lastVol ?? vol) == vol ? '$first-$lastPage' : '$first-$lastVol:$lastPage';
  }

  /// Part of the text is from another typing of the print: no vowel marks there.
  bool get fromOtherCopy => copies.split(';').contains('jk');
}

/// Lisan's entries for a root key (QAC's spelling), in the book's order, through lisan_root_link
/// (d03, roots.csv). [db] is the dictionary file (lane.sqlite); null: not in this build.
Future<List<LisanEntry>> lisanEntries(Database? db, String rootBw) async {
  if (db == null) return const [];
  final rows = await db.rawQuery(
    'SELECT r.place, r.vol, r.page, r.last_vol, r.last_page, r.copies, r.text FROM lisan_root_link l '
    'JOIN lisan_record r ON r.place = l.place WHERE l.root_bw = ? ORDER BY l.rank',
    [rootBw],
  );
  final out = <LisanEntry>[];
  for (final r in rows) {
    final vol = r['vol'] as int, page = r['page'] as int?, text = r['text'] as String;
    final marks = lisanNoteMarks(text, page == null ? null : '$vol:$page');
    final notes = <(String, String)>[];
    for (final MapEntry(key: p, value: nums) in marks.entries) {
      final n = await db.rawQuery('SELECT text FROM lisan_note WHERE place = ?', ['editor:$p']);
      if (n.isEmpty) continue;
      for (final (number, note) in lisanNotes(n.first['text'] as String)) {
        if (nums.contains(number)) notes.add((p, note));
      }
    }
    out.add(
      LisanEntry(
        r['place'] as String,
        vol,
        page,
        r['last_vol'] as int?,
        r['last_page'] as int?,
        r['copies'] as String,
        text,
        notes,
      ),
    );
  }
  return out;
}

final _pageMark = RegExp(r'<page n="([^"<>]*)"/>');
final _noteMark = RegExp('\u00AB([0-9\u0660-\u0669\u06F0-\u06F9]+)\u00BB');

/// The number of a note mark, whatever its digits.
int digits(String s) {
  var n = 0;
  for (final c in s.runes) {
    final d = c >= 0x06F0 ? c - 0x06F0 : (c >= 0x0660 ? c - 0x0660 : c - 0x30);
    n = n * 10 + d;
  }
  return n;
}

/// The note marks of [text], by the page ('V:P') they are on: the notes are numbered page by page.
/// [page] is the page the text starts on, when it does not open with a page marker.
Map<String, Set<int>> lisanNoteMarks(String text, String? page) {
  final out = <String, Set<int>>{};
  var at = 0;
  var current = page;
  for (final m in _pageMark.allMatches(text)) {
    _marksIn(text.substring(at, m.start), current, out);
    current = m[1];
    at = m.end;
  }
  _marksIn(text.substring(at), current, out);
  return out;
}

void _marksIn(String s, String? page, Map<String, Set<int>> out) {
  if (page == null) return;
  for (final m in _noteMark.allMatches(s)) {
    (out[page] ??= {}).add(digits(m[1]!));
  }
}

/// The notes of a page's editor record, each with its number: a note starts with "(N)" at the start
/// of a line; a line without one continues the note before it.
List<(int, String)> lisanNotes(String record) {
  final out = <(int, String)>[];
  final start = RegExp(r'^\s*\(([0-9\u0660-\u0669\u06F0-\u06F9]+)\)');
  for (final line in record.split('\n')) {
    if (line.trim().isEmpty) continue;
    final m = start.firstMatch(line);
    if (m != null) {
      out.add((digits(m[1]!), line.trim()));
    } else if (out.isNotEmpty) {
      final (n, t) = out.removeLast();
      out.add((n, '$t ${line.trim()}'));
    }
  }
  return out;
}

/// The paragraphs of a record as the reader sees them. Only markup goes: a line OpenITI wraps ("~~")
/// joins the line before; its paragraph signs ("# ") and milestones ("ms12") are taken out.
List<String> lisanParagraphs(String text) {
  final t = text
      .replaceAll(RegExp(r'\n~~'), ' ')
      .replaceAll(RegExp(r' ?\bms\d+\b'), '')
      .replaceAll(RegExp(r'^# ', multiLine: true), '');
  return [
    for (final p in t.split('\n'))
      if (p.trim().isNotEmpty) p.trim(),
  ];
}

/// [s] as the Hafs font can draw it: Hafs has no glyph for alif madda (U+0622), so it is drawn as
/// alif and the madda mark (U+0627 U+0653), Unicode's decomposition of the same letter. Only the drawing
/// changes; the stored text keeps U+0622.
String forHafs(String s) => s.replaceAll(String.fromCharCode(0x0622), String.fromCharCodes(const [0x0627, 0x0653]));

final _heading = RegExp('^([\u0621-\u064A\u0640\u064B-\u0652\u0670]+)\\s*:');
final _titleTag = RegExp(r'^<span data-type="title" id=toc-\d+>([^<]*)</span>');

/// Where the heading ("root:", or the copy's title tag in al-Mufradat and al-Nihaya) of an entry's first
/// paragraph ends; 0 when there is none.
int lisanHeadingEnd(String paragraph) =>
    _titleTag.firstMatch(paragraph)?.end ?? _heading.firstMatch(paragraph)?.end ?? 0;

/// A paragraph for the screen: page markers as small page labels, note marks small in the accent
/// colour, other tags left out; the heading ("root:") of the entry's first paragraph in the accent.
/// [marks] (ranges of [paragraph], in order) are drawn on [markColor], the [current] one stronger;
/// [currentAt] is told where the current one is in the span's text.
TextSpan lisanSpan(
  String paragraph,
  TextStyle style,
  Color accent, {
  bool first = false,
  List<(int, int)> marks = const [],
  int current = -1,
  Color? markColor,
  void Function(int start, int end)? currentAt,
}) {
  final small = TextStyle(fontSize: (style.fontSize ?? 20) * 0.55, color: accent);
  final spans = <InlineSpan>[];
  var plain = 0;
  void add(InlineSpan s) {
    spans.add(s);
    plain += s.toPlainText(includeSemanticsLabels: false).length;
  }

  // paragraph[a, b), with the marks in it
  void text(int a, int b) {
    var at = a;
    for (final (i, (s, e)) in marks.indexed) {
      if (e <= at || s >= b) continue;
      final from = s > at ? s : at, to = e < b ? e : b;
      if (from > at) add(hafsSpan(forHafs(paragraph.substring(at, from)), style));
      final start = plain;
      final c = markColor ?? accent;
      add(
        hafsSpan(
          forHafs(paragraph.substring(from, to)),
          style.copyWith(backgroundColor: c.withValues(alpha: i == current ? 0.45 : 0.18)),
        ),
      );
      if (i == current) currentAt?.call(start, plain);
      at = to;
    }
    if (b > at) add(hafsSpan(forHafs(paragraph.substring(at, b)), style));
  }

  var at = 0;
  if (first) {
    final t = _titleTag.firstMatch(paragraph);
    if (t != null) {
      add(hafsSpan(forHafs(t[1]!), style.copyWith(color: accent, fontWeight: FontWeight.w600)));
      at = t.end;
    }
    final h = t == null ? _heading.firstMatch(paragraph) : null;
    if (h != null) {
      add(hafsSpan(forHafs(h[0]!), style.copyWith(color: accent, fontWeight: FontWeight.w600)));
      at = h.end;
    }
  }
  final token = RegExp('<page n="([^"<>]*)"/>|\u00AB([0-9\u0660-\u0669\u06F0-\u06F9]+)\u00BB|<[^<>]*>');
  for (final m in token.allMatches(paragraph, at)) {
    if (m.start > at) text(at, m.start);
    if (m[1] != null) {
      add(TextSpan(text: ' \u2039${m[1]}\u203A ', style: small));
    } else if (m[2] != null) {
      add(TextSpan(text: '(${m[2]})', style: small));
    }
    at = m.end;
  }
  if (at < paragraph.length) text(at, paragraph.length);
  return TextSpan(style: style, children: spans);
}

/// Where Lisan explains a word (d05, words.csv, in lisan_word): the entry, and which occurrence of the
/// word's text there.
class LisanPlace {
  const LisanPlace(this.place, this.occurrence, this.word);
  final String place, word;
  final int occurrence;
}

/// The places Lisan explains the words [(root key, lemma)], by root key.
Future<Map<String, LisanPlace>> lisanPlaces(Database? db, Iterable<(String, String)> words) async {
  final out = <String, LisanPlace>{};
  if (db == null) return out;
  for (final (root, lemma) in words) {
    final r = await db.rawQuery('SELECT place, occurrence, word FROM lisan_word WHERE root_bw = ? AND lemma_ar = ?', [
      root,
      lemma,
    ]);
    if (r.isNotEmpty && !out.containsKey(root)) {
      out[root] = LisanPlace(r.first['place'] as String, r.first['occurrence'] as int, r.first['word'] as String);
    }
  }
  return out;
}

/// What the Lisan tab marks: the [place] where Lisan explains a word, or else every occurrence of
/// [lemma] in the entries (a search on the screen: the word's letters, after wa-/fa-, bi-/li-/ka- and
/// the article).
class LisanFocus {
  const LisanFocus({this.place, this.lemma, this.quote});
  final LisanPlace? place;
  final String? lemma;
  final LisanQuote? quote; // al-Mufradat's verse reference, al-Nihaya's hadith quotation: marked first
}

/// The [n]-th match of [pattern] in the record [place] (counted on the record's whole text, as d12 and
/// d22 count them): where al-Raghib cites a verse, or Ibn al-Athir quotes a hadith.
class LisanQuote {
  const LisanQuote(this.place, this.pattern, this.n);
  final String place;
  final RegExp pattern;
  final int n;
}

/// The mark of [q] in [entries]: the match's first line, as a range of its paragraph.
List<LisanMark> quoteMarks(List<LisanEntry> entries, LisanQuote q) {
  final e = entries.indexWhere((x) => x.place == q.place);
  if (e < 0) return const [];
  final text = entries[e].text;
  final ms = q.pattern.allMatches(text).toList();
  if (q.n < 1 || q.n > ms.length) return const [];
  final m = ms[q.n - 1];
  var paragraph = -1, lineStart = 0;
  for (final line in text.split('\n')) {
    final lineEnd = lineStart + line.length;
    if (line.trim().isNotEmpty) paragraph++;
    if (m.start <= lineEnd && line.trim().isNotEmpty) {
      final lead = line.length - line.trimLeft().length;
      final p = lisanParagraphs(text);
      if (paragraph >= p.length || p[paragraph] != line.trim()) return const [];
      final start = (m.start - lineStart - lead).clamp(0, p[paragraph].length);
      final end = (m.end - lineStart - lead).clamp(start, p[paragraph].length);
      return [(entry: e, paragraph: paragraph, start: start, end: end)];
    }
    lineStart = lineEnd + 1;
  }
  return const [];
}

/// A marked word: the entry (index), its paragraph (index in [lisanParagraphs]) and the range there.
typedef LisanMark = ({int entry, int paragraph, int start, int end});

/// The Quran's spelling of a lemma as the dictionaries write it (d05's usual_spelling): hamza on the
/// line and alif inside the word as alif madda (qur'an), at its end as hamza on alif and alif maqsura.
String usualSpelling(String lemma) {
  final w = normalized(lemma).replaceAllMapped(RegExp('\u0621(\u064E?)\u0627\$'), (m) => '\u0623${m[1]}\u0649');
  return w.replaceAll(RegExp('\u0621\u064E?\u0627'), '\u0622');
}

final _arabicToken = RegExp('[\u0621-\u063A\u0641-\u0655\u0670\u0671]+');

/// Whether [token] is one of the bare spellings [targets] once wa-/fa-, bi-/li-/ka- and the article are
/// taken off (d05's peel).
bool lisanTokenIs(String token, Set<String> targets) {
  final b = bare(token);
  final out = [b];
  if (b.length > 3 && (b.startsWith('\u0648') || b.startsWith('\u0641'))) out.add(b.substring(1));
  for (final w in [...out]) {
    if (w.length > 3 && '\u0628\u0644\u0643'.contains(w[0])) out.add(w.substring(1));
  }
  for (final w in [...out]) {
    if (w.length > 3 && (w.startsWith('\u0627\u0644') || w.startsWith('\u0644\u0644'))) out.add(w.substring(2));
  }
  return out.any(targets.contains);
}

/// The marks of [focus] in [entries], in reading order.
List<LisanMark> lisanMarks(List<LisanEntry> entries, LisanFocus focus) {
  final quote = focus.quote;
  if (quote != null) {
    final q = quoteMarks(entries, quote);
    if (q.isNotEmpty) return q;
  }
  final out = <LisanMark>[];
  final place = focus.place;
  if (place != null) {
    final e = entries.indexWhere((e) => e.place == place.place);
    if (e < 0) return out;
    var n = 0;
    for (final (i, p) in lisanParagraphs(entries[e].text).indexed) {
      for (var at = p.indexOf(place.word); at >= 0; at = p.indexOf(place.word, at + place.word.length)) {
        if (++n == place.occurrence) return [(entry: e, paragraph: i, start: at, end: at + place.word.length)];
      }
    }
    return out;
  }
  final lemma = focus.lemma;
  if (lemma == null || lemma.isEmpty) return out;
  final w = usualSpelling(lemma);
  final targets = {bare(w), bare(w.replaceAll('\u0670', '\u0627'))};
  for (final (e, entry) in entries.indexed) {
    for (final (i, p) in lisanParagraphs(entry.text).indexed) {
      final skip = i == 0 ? lisanHeadingEnd(p) : 0;
      for (final m in _arabicToken.allMatches(p, skip)) {
        if (lisanTokenIs(m[0]!, targets)) out.add((entry: e, paragraph: i, start: m.start, end: m.end));
      }
    }
  }
  return out;
}

/// Lisan's entries for one root, a tab of the dictionary screen: each entry's text, right to left,
/// then the editors' notes it refers to. A word tapped or selected goes to [onWord]. With a [focus],
/// the tab opens at the place where Lisan explains the word, or marks each occurrence of it, with a
/// bar to go from one to the next.
class LisanView extends StatefulWidget {
  const LisanView({
    super.key,
    required this.entries,
    this.onWord,
    this.focus,
    this.name = 'lisan',
    this.title = lisanTitle,
    this.short = 'Lis\u0101n',
    this.citation = lisanCitation,
    this.explainsHere = 'Lis\u0101n explains the word here',
  });
  final List<LisanEntry>? entries; // null: loading
  final WordLookup? onWord;
  final LisanFocus? focus;
  final String name; // the keys' prefix: lisan, mufradat, nihaya
  final String title, short, citation, explainsHere; // short: the name in a line, 'Lis\u0101n'

  @override
  State<LisanView> createState() => _LisanViewState();
}

class _LisanViewState extends State<LisanView> {
  final _scroll = ScrollController();
  final _current = GlobalKey();
  List<LisanEntry>? _for; // the entries [_marks] were found in
  List<LisanMark> _marks = const [];
  bool _quoted = false; // the mark is the quotation of the focus
  int _at = 0;
  (int, int)? _currentText; // where the current mark is in its paragraph's span

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  void _find() {
    final entries = widget.entries, focus = widget.focus;
    if (entries == null || identical(entries, _for)) return;
    _for = entries;
    _marks = focus == null ? const [] : lisanMarks(entries, focus);
    _quoted = focus?.quote != null && quoteMarks(entries, focus!.quote!).isNotEmpty;
    _at = 0;
    if (_marks.isNotEmpty) WidgetsBinding.instance.addPostFrameCallback((_) => _reveal());
  }

  void _go(int step) {
    setState(() => _at = (_at + step) % _marks.length);
    WidgetsBinding.instance.addPostFrameCallback((_) => _reveal());
  }

  /// Scrolls the current mark to a third of the way down the screen.
  void _reveal() {
    if (!mounted || !_scroll.hasClients) return;
    final box = _current.currentContext?.findRenderObject();
    if (box == null) return;
    RenderParagraph? found;
    void visit(RenderObject o) {
      if (found != null) return;
      if (o is RenderParagraph) {
        found = o;
      } else {
        o.visitChildren(visit);
      }
    }

    visit(box);
    final at = _currentText, paragraph = found;
    Rect? rect;
    if (paragraph != null && at != null) {
      final boxes = paragraph.getBoxesForSelection(TextSelection(baseOffset: at.$1, extentOffset: at.$2));
      if (boxes.isNotEmpty) rect = boxes.first.toRect();
    }
    final target = paragraph ?? box;
    final viewport = RenderAbstractViewport.maybeOf(target);
    if (viewport == null) return;
    final offset = viewport.getOffsetToReveal(target, 0.3, rect: rect).offset;
    final position = _scroll.position;
    _scroll.jumpTo(offset.clamp(position.minScrollExtent, position.maxScrollExtent));
  }

  @override
  Widget build(BuildContext context) {
    _find();
    final entries = widget.entries;
    if (entries == null) return const SizedBox.expand();
    if (entries.isEmpty) {
      return Center(child: Text('No ${widget.short} entry is linked to this root.', textDirection: TextDirection.ltr));
    }
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final small = Theme.of(context).textTheme.bodySmall;
    final text = TextStyle(fontSize: size.arabicSize * 0.7, height: 1.9, color: pal.ink);
    final note = text.copyWith(fontSize: size.arabicSize * 0.55);
    final view = LookupArea(
      onWord: widget.onWord,
      child: CustomScrollView(
        key: ValueKey(widget.name),
        controller: _scroll,
        slivers: [
          for (final (n, e) in entries.indexed) ...[
            SliverToBoxAdapter(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
                child: Directionality(
                  textDirection: TextDirection.ltr,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${widget.title}  ${e.pages}',
                        key: ValueKey('${widget.name}_entry_${e.place}'),
                        style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600, color: pal.accent),
                      ),
                      if (e.fromOtherCopy)
                        Text(
                          'Part of this entry is missing from Sh\u0101mila\u2019s copy and comes from another typing '
                          'of the same print (al-J\u0101mi\u02BF al-Kab\u012Br), which has no vowel marks.',
                          style: small,
                        ),
                    ],
                  ),
                ),
              ),
            ),
            _paragraphs(n, e, text, pal.accent),
            if (e.notes.isNotEmpty)
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
                sliver: SliverList.list(
                  children: [
                    Text("Editors' notes", textDirection: TextDirection.ltr, style: small),
                    for (final (p, n) in e.notes)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text.rich(
                          TextSpan(
                            children: [
                              TextSpan(
                                text: '\u2039$p\u203A ',
                                style: TextStyle(fontSize: note.fontSize! * 0.6, color: pal.accent),
                              ),
                              hafsSpan(forHafs(n), note),
                            ],
                          ),
                          textDirection: TextDirection.rtl,
                        ),
                      ),
                  ],
                ),
              ),
          ],
          SliverToBoxAdapter(
            child: Padding(
              padding: EdgeInsets.fromLTRB(16, 12, 16, _marks.isEmpty ? 32 : 80),
              child: Text(
                '${widget.citation} Page numbers in \u2039 \u203A are the print\u2019s.',
                textDirection: TextDirection.ltr,
                style: small,
              ),
            ),
          ),
        ],
      ),
    );
    if (_marks.isEmpty) return view;
    return Stack(
      children: [
        Positioned.fill(child: view),
        Positioned(left: 12, right: 12, bottom: 12, child: _bar(pal)),
      ],
    );
  }

  /// "Lisān explains the word here", or "The word 2 of 7 in Lisān" with the previous and next buttons.
  Widget _bar(Palette pal) {
    final place = widget.focus?.place != null || _quoted;
    final label = place ? widget.explainsHere : 'The word ${_at + 1} of ${_marks.length} in ${widget.short}';
    return Material(
      key: ValueKey('${widget.name}_bar'),
      elevation: 3,
      color: pal.paper,
      borderRadius: BorderRadius.circular(24),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
        child: Row(
          textDirection: TextDirection.ltr,
          children: [
            if (!place)
              IconButton(
                key: ValueKey('${widget.name}_previous'),
                tooltip: 'Previous',
                icon: const Icon(Icons.keyboard_arrow_up),
                onPressed: _marks.length > 1 ? () => _go(-1) : null,
              ),
            Expanded(
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
                child: Text(
                  label,
                  key: ValueKey('${widget.name}_bar_label'),
                  textAlign: TextAlign.center,
                  textDirection: TextDirection.ltr,
                  style: TextStyle(color: pal.accent),
                ),
              ),
            ),
            if (!place)
              IconButton(
                key: ValueKey('${widget.name}_next'),
                tooltip: 'Next',
                icon: const Icon(Icons.keyboard_arrow_down),
                onPressed: _marks.length > 1 ? () => _go(1) : null,
              ),
          ],
        ),
      ),
    );
  }

  /// An entry's paragraphs. An entry with marks is laid out whole, so that the screen can go to any of
  /// them; the others are built as they scroll into view.
  Widget _paragraphs(int n, LisanEntry e, TextStyle text, Color accent) {
    final paragraphs = lisanParagraphs(e.text);
    final marks = [
      for (final m in _marks)
        if (m.entry == n) m,
    ];
    Widget paragraph(int i) {
      final here = [
        for (final m in marks)
          if (m.paragraph == i) m,
      ];
      final current = _marks.isEmpty ? null : _marks[_at];
      final c = current != null && current.entry == n && current.paragraph == i ? here.indexOf(current) : -1;
      return Padding(
        key: c >= 0 ? _current : null,
        padding: const EdgeInsets.only(bottom: 6),
        child: LookupText(
          lisanSpan(
            paragraphs[i],
            text,
            accent,
            first: i == 0,
            marks: [for (final m in here) (m.start, m.end)],
            current: c,
            currentAt: (a, b) => _currentText = (a, b),
          ),
          onWord: widget.onWord,
          textAlign: TextAlign.justify,
        ),
      );
    }

    return SliverPadding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      sliver: marks.isEmpty
          ? SliverList.builder(itemCount: paragraphs.length, itemBuilder: (context, i) => paragraph(i))
          : SliverToBoxAdapter(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [for (var i = 0; i < paragraphs.length; i++) paragraph(i)],
              ),
            ),
    );
  }
}

/// The Word screen's line for Lisan: which entries the word's roots have, whether Lisan explains the
/// word at a place of its own ([places], d05), and a button to each root's entries in the dictionary
/// screen, which opens at that place or marks the word's occurrences.
class LisanWordSection extends StatelessWidget {
  const LisanWordSection({
    super.key,
    required this.entries,
    required this.roots,
    required this.onFullEntry,
    this.places = const {},
  });
  final Map<String, List<(String place, String pages)>>? entries; // by root key; null: loading
  final Map<String, LisanPlace> places; // by root key
  final List<(String bw, String ar)> roots;
  final void Function(String rootBw, String rootAr) onFullEntry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    Widget line(String s, {TextStyle? style, Key? key}) =>
        Text(s, key: key, textDirection: TextDirection.ltr, style: style ?? theme.bodySmall);
    final entries = this.entries;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        line(lisanTitle, style: theme.titleMedium),
        const SizedBox(height: 4),
        if (entries == null)
          line('Loading...')
        else if (roots.isEmpty)
          line('This word has no root.')
        else
          for (final (bw, ar) in roots)
            if ((entries[bw] ?? const []).isEmpty)
              line('No entry is linked to this root.', key: ValueKey('lisan_none_$bw'))
            else
              Row(
                textDirection: TextDirection.ltr,
                children: [
                  Expanded(
                    child: line(
                      places[bw] != null
                          ? 'Ibn Man\u1E93\u016Br explains this word in the entry on '
                                '${entries[bw]!.firstWhere((e) => e.$1 == places[bw]!.place, orElse: () => entries[bw]!.first).$2}; '
                                'the entry opens there.'
                          : 'Ibn Man\u1E93\u016Br, ${entries[bw]!.length == 1 ? 'entry' : 'entries'} on '
                                '${entries[bw]!.map((e) => e.$2).join(', ')}; the word is marked where it occurs.',
                      key: ValueKey('lisan_line_$bw'),
                    ),
                  ),
                  FullEntryButton(key: ValueKey('lisan_$bw'), rootAr: ar, onPressed: () => onFullEntry(bw, ar)),
                ],
              ),
      ],
    );
  }
}

/// For the Word screen: each root's Lisan entries (place, pages), without their text.
Future<Map<String, List<(String, String)>>> lisanHeads(Database? db, List<String> roots) async {
  final out = <String, List<(String, String)>>{};
  if (db == null) return out;
  for (final root in roots) {
    final rows = await db.rawQuery(
      'SELECT r.place, r.vol, r.page, r.last_vol, r.last_page FROM lisan_root_link l '
      'JOIN lisan_record r ON r.place = l.place WHERE l.root_bw = ? ORDER BY l.rank',
      [root],
    );
    out[root] = [
      for (final r in rows)
        (
          r['place'] as String,
          LisanEntry(
            r['place'] as String,
            r['vol'] as int,
            r['page'] as int?,
            r['last_vol'] as int?,
            r['last_page'] as int?,
            '',
            '',
            const [],
          ).pages,
        ),
    ];
  }
  return out;
}
