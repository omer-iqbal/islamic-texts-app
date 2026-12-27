/// The rijal books on screen: a tile on the home screen for each edition, the list of its entries with
/// a search by name or number, and an entry in the print's text as stored in data/text.
///
/// The stored text is complete; only the drawing changes (shamelaSpan): page markers are small page
/// labels, heading tags headings. The copy's square brackets stay where they are, drawn smaller and
/// grey: a tap says what they are (the user, 2026-12-23): text in brackets is a reading of Abu
/// al-Ashbal's edition; an empty pair at the start opens an entry 'Awwama does not number.
///
/// Every correction shows (the user, 2026-12-23): where an entry's number or key differs from the print, the
/// list says so in a word (corrected, second run, used again) and the entry says what the print has; a
/// number the print gives to more than one entry is shown with its key's place (3400-2). The modern editor's
/// footnotes of the entry's pages (Tahdhib al-Kamal) are under its text, closed until tapped.
library;

import 'package:flutter/gestures.dart' show TapGestureRecognizer;
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../hadith.dart' show hafs, hafsSpan;
import '../lisan.dart' show forHafs;
import '../page_bar.dart';
import '../pinch.dart';
import '../settings.dart';
import '../shamela_text.dart';
import 'rijal.dart';

typedef HomeTile = Widget Function(String key, String ar, String en, VoidCallback onTap);

const variantNote = "In brackets: the reading of Abu al-Ashbal's edition (Dar al-'Asima, 1416 AH), not 'Awwama's.";
const unnumberedNote = "Empty brackets: an entry 'Awwama does not number (a cross-reference).";

/// A home tile for each rijal book of this build; nothing when it has none.
class RijalTiles extends StatelessWidget {
  const RijalTiles({super.key, required this.tile});
  final HomeTile tile;

  @override
  Widget build(BuildContext context) => FutureBuilder<(Rijal, List<RijalEdition>)?>(
    future: () async {
      final r = await Rijal.open();
      return r == null ? null : (r, await r.editions());
    }(),
    builder: (context, snap) {
      final data = snap.data;
      if (data == null) return const SizedBox.shrink();
      final (rijal, editions) = data;
      return Column(
        children: [
          for (final e in editions)
            tile(
              'home_rijal_${e.book}',
              e.titleAr,
              'Narrators',
              () => Navigator.of(context).push(SlideFromRight((_) => RijalBookScreen(rijal: rijal, edition: e))),
            ),
        ],
      );
    },
  );
}

/// An edition's records in reading order, searched by name (letters only) or by number.
class RijalBookScreen extends StatefulWidget {
  const RijalBookScreen({super.key, required this.rijal, required this.edition});
  final Rijal rijal;
  final RijalEdition edition;

  @override
  State<RijalBookScreen> createState() => _RijalBookScreenState();
}

class _RijalBookScreenState extends State<RijalBookScreen> {
  List<RijalRow>? _rows;
  Set<String>? _found; // null: no search
  String _query = '';

  @override
  void initState() {
    super.initState();
    widget.rijal.rows(widget.edition.id).then((rows) {
      if (mounted) setState(() => _rows = rows);
    });
  }

  Future<void> _search(String q) async {
    _query = q;
    final digits = asciiOnly(q.trim());
    if (q.trim().isEmpty) {
      setState(() => _found = null);
    } else if (RegExp(r'^\d+$').hasMatch(digits)) {
      setState(
        () => _found = {
          for (final r in _rows ?? const <RijalRow>[])
            if (r.number == digits) r.place,
        },
      );
    } else {
      final found = await widget.rijal.search(widget.edition.id, q);
      if (mounted && q == _query) setState(() => _found = found);
    }
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final small = Theme.of(context).textTheme.bodySmall;
    final rows = [
      for (final r in _rows ?? const <RijalRow>[])
        if (_found == null || _found!.contains(r.place)) r,
    ];
    final entries = (_rows ?? const []).where((r) => r.kind == 'entry' || r.kind == 'unnumbered').length;
    final refs = (_rows ?? const []).where((r) => r.kind == 'ref').length;
    final ed = widget.edition;
    final count = [
      '$entries entries${refs == 0 ? '' : ', $refs cross-references'}',
      ed.editor.isEmpty ? ed.author : '${ed.author}, ed. ${ed.editor}',
    ].join(' \u00B7 ');
    return Scaffold(
      appBar: PageBar(title: Text(widget.edition.title, textDirection: TextDirection.ltr)),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
            child: TextField(
              key: const ValueKey('rijal_search'),
              textDirection: TextDirection.rtl,
              decoration: const InputDecoration(
                hintText: 'Name or number',
                hintTextDirection: TextDirection.ltr,
                prefixIcon: Icon(Icons.search),
                isDense: true,
              ),
              onChanged: _search,
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
            child: Align(
              alignment: Alignment.centerLeft,
              child: Text(
                _rows == null
                    ? ''
                    : _found == null
                    ? count
                    : '${rows.length} found',
                key: const ValueKey('rijal_count'),
                textDirection: TextDirection.ltr,
                style: small,
              ),
            ),
          ),
          Expanded(
            child: ListView.builder(
              key: const ValueKey('rijal_list'),
              itemCount: rows.length,
              itemBuilder: (context, i) {
                final r = rows[i];
                if (!r.opens) {
                  return Padding(
                    padding: const EdgeInsets.fromLTRB(16, 14, 16, 4),
                    child: Text(
                      r.name,
                      textDirection: TextDirection.rtl,
                      maxLines: 3,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: size.arabicSize * 0.7, color: pal.accent, fontWeight: FontWeight.w600),
                    ),
                  );
                }
                final tags = rijalTags(r.note);
                final label = rijalLabel(r.place, r.number);
                final what = switch (r.kind) {
                  'entry' || 'unnumbered' => [label, ...tags].join(' \u00B7 '),
                  'ref' => 'Cross-reference',
                  'front' => label.isEmpty ? 'Front matter' : label,
                  'head' => 'Heading, with text',
                  _ => 'Preface',
                };
                final head = r.kind == 'head';
                return ListTile(
                  key: ValueKey('rijal_${r.place}'),
                  title: r.name.isEmpty
                      ? null
                      : Text.rich(
                          hafsSpan(
                            forHafs(r.name),
                            TextStyle(
                              fontSize: size.arabicSize * (head ? 0.7 : 0.65),
                              color: head ? pal.accent : pal.ink,
                              fontWeight: head ? FontWeight.w600 : null,
                            ),
                          ),
                          textDirection: TextDirection.rtl,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                  subtitle: Text(
                    r.page == null ? what : '$what \u00B7 ${rijalPages(r.page)}',
                    textDirection: TextDirection.ltr,
                    style: small,
                  ),
                  onTap: () async {
                    final e = await widget.rijal.entry(widget.edition.id, r.place);
                    if (e == null || !context.mounted) return;
                    await Navigator.of(context).push(
                      SlideFromRight((_) => RijalEntryScreen(rijal: widget.rijal, edition: widget.edition, entry: e)),
                    );
                  },
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}

/// ASCII digits for Arabic-Indic ones; anything else kept.
String asciiOnly(String s) =>
    s.replaceAllMapped(RegExp('[\u0660-\u0669]'), (m) => String.fromCharCode(m[0]!.codeUnitAt(0) - 0x0660 + 0x30));

/// One entry in the print's text, with the entries before and after it.
class RijalEntryScreen extends StatefulWidget {
  const RijalEntryScreen({super.key, required this.rijal, required this.edition, required this.entry});
  final Rijal rijal;
  final RijalEdition edition;
  final RijalEntry entry;

  @override
  State<RijalEntryScreen> createState() => _RijalEntryScreenState();
}

class _RijalEntryScreenState extends State<RijalEntryScreen> {
  late RijalEntry _e = widget.entry;
  RijalEntry? _before, _after;
  List<(String, String)> _notes = const [];
  final _scroll = ScrollController();
  final _taps = <TapGestureRecognizer>[];

  @override
  void initState() {
    super.initState();
    _around();
  }

  @override
  void dispose() {
    _scroll.dispose();
    for (final t in _taps) {
      t.dispose();
    }
    super.dispose();
  }

  Future<void> _around() async {
    final e = _e;
    final front = e.kind == 'front' || e.kind == 'intro';
    final before = await widget.rijal.step(widget.edition.id, e.seq, -1, front: front);
    final after = await widget.rijal.step(widget.edition.id, e.seq, 1, front: front);
    final notes = await widget.rijal.editorNotes(widget.edition.id, rijalPageList(e.page, e.lastPage));
    if (!mounted || e != _e) return;
    setState(() {
      _before = before;
      _after = after;
      _notes = notes;
    });
  }

  void _go(RijalEntry e) {
    setState(() {
      _e = e;
      _before = _after = null;
      _notes = const [];
    });
    if (_scroll.hasClients) _scroll.jumpTo(0);
    _around();
  }

  void _explain(String note) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(note, textDirection: TextDirection.ltr)));
  }

  /// A paragraph: the copy's brackets drawn as a variant, a tap explaining them; the rest as
  /// shamelaSpan draws a Shamela text.
  TextSpan _paragraph(String text, TextStyle style, Color accent, String? page) {
    final variant = style.copyWith(fontSize: (style.fontSize ?? 20) * 0.8, color: style.color?.withValues(alpha: 0.5));
    final spans = <InlineSpan>[];
    var at = 0;
    for (final m in RegExp(r'\[[^\[\]\n]*\]').allMatches(text)) {
      if (m.start > at) spans.add(shamelaSpan(text.substring(at, m.start), style, accent, page: page, markers: false));
      final tap = TapGestureRecognizer()..onTap = () => _explain(m[0] == '[]' ? unnumberedNote : variantNote);
      _taps.add(tap);
      final shown = m[0]!.replaceAllMapped(RegExp('<page n=["\']([^"\'<>]*)["\']/>'), (p) => ' \u2039${p[1]}\u203A ');
      spans.add(
        TextSpan(text: forHafs(shown.replaceAll(RegExp('<[^<>]*>'), '')), style: variant.merge(hafs), recognizer: tap),
      );
      at = m.end;
    }
    if (at < text.length) spans.add(shamelaSpan(text.substring(at), style, accent, page: page, markers: false));
    return TextSpan(style: style, children: spans);
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final e = _e;
    final text = TextStyle(fontSize: size.arabicSize * 0.75, height: 1.9, color: pal.ink);
    final small = Theme.of(context).textTheme.bodySmall;
    final label = Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent);
    for (final t in _taps) {
      t.dispose();
    }
    _taps.clear();
    final paragraphs = shamelaParagraphs(rijalShown(e.text));
    final pages = shamelaStartPages(paragraphs, e.page);
    String name(RijalEntry x) {
      final label = rijalLabel(x.place, x.number);
      return switch (x.kind) {
        'front' => '${label.isEmpty ? 'Front matter' : label}, ${rijalPages(x.page)}',
        _ when label.isNotEmpty => label,
        'intro' => 'Preface',
        _ => 'Cross-reference, ${rijalPages(x.page)}',
      };
    }

    final numbered = rijalLabel(e.place, e.number);
    final note = rijalNote(e.note, place: e.place, number: e.number);
    return PinchTextSize(
      child: Scaffold(
        appBar: PageBar(
          title: Text(switch (e.kind) {
            _ when numbered.isNotEmpty => numbered,
            'ref' => 'Cross-reference',
            'front' => 'Front matter',
            _ => widget.edition.title,
          }, textDirection: TextDirection.ltr),
        ),
        body: CustomScrollView(
          key: const ValueKey('rijal_text'),
          controller: _scroll,
          slivers: [
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
              sliver: SliverList.list(
                children: [
                  Text(
                    rijalCitation(widget.edition, e),
                    key: const ValueKey('rijal_citation'),
                    textDirection: TextDirection.ltr,
                    style: small,
                  ),
                  if (note != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Text(
                        note,
                        key: const ValueKey('rijal_note'),
                        textDirection: TextDirection.ltr,
                        style: label,
                      ),
                    ),
                ],
              ),
            ),
            SliverPadding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              sliver: SliverList.builder(
                itemCount: paragraphs.length,
                itemBuilder: (context, i) => Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Text.rich(
                    _paragraph(paragraphs[i], text, pal.accent, pages[i]),
                    textDirection: TextDirection.rtl,
                    textAlign: TextAlign.justify,
                  ),
                ),
              ),
            ),
            if (_notes.isNotEmpty)
              SliverPadding(
                padding: const EdgeInsets.symmetric(horizontal: 8),
                sliver: SliverToBoxAdapter(
                  child: ExpansionTile(
                    key: const ValueKey('rijal_editor'),
                    tilePadding: const EdgeInsets.symmetric(horizontal: 8),
                    title: Text(
                      widget.edition.editor.isEmpty
                          ? "The print's footnotes on these pages"
                          : "The editor's footnotes on these pages (${widget.edition.editor}; not the author's)",
                      textDirection: TextDirection.ltr,
                      style: label,
                    ),
                    children: [
                      for (final (page, notes) in _notes) ...[
                        Align(
                          alignment: Alignment.centerLeft,
                          child: Padding(
                            padding: const EdgeInsets.fromLTRB(8, 8, 8, 2),
                            child: Text(
                              rijalPages(page),
                              key: ValueKey('rijal_editor_$page'),
                              textDirection: TextDirection.ltr,
                              style: small,
                            ),
                          ),
                        ),
                        for (final para in shamelaParagraphs(notes))
                          Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                            child: Text.rich(
                              shamelaSpan(
                                para,
                                TextStyle(fontSize: size.arabicSize * 0.6, height: 1.8, color: pal.ink),
                                pal.accent,
                                markers: false,
                              ),
                              textDirection: TextDirection.rtl,
                              textAlign: TextAlign.justify,
                            ),
                          ),
                      ],
                    ],
                  ),
                ),
              ),
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
              sliver: SliverToBoxAdapter(
                child: Directionality(
                  textDirection: TextDirection.ltr,
                  child: Row(
                    children: [
                      Expanded(
                        child: Align(
                          alignment: Alignment.centerLeft,
                          child: _before == null
                              ? null
                              : TextButton.icon(
                                  key: const ValueKey('rijal_before'),
                                  onPressed: () => _go(_before!),
                                  icon: const Icon(Icons.chevron_left),
                                  label: Text(name(_before!), textDirection: TextDirection.ltr),
                                ),
                        ),
                      ),
                      Expanded(
                        child: Align(
                          alignment: Alignment.centerRight,
                          child: _after == null
                              ? null
                              : TextButton.icon(
                                  key: const ValueKey('rijal_after'),
                                  onPressed: () => _go(_after!),
                                  iconAlignment: IconAlignment.end,
                                  icon: const Icon(Icons.chevron_right),
                                  label: Text(name(_after!), textDirection: TextDirection.ltr),
                                ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
