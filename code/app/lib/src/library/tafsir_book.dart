/// A tafsir read as a book, from the Library: its author's introduction, then the surahs, each opening
/// where the work begins on it (its introduction to the surah, or its first passage). The search box finds
/// a surah by name or number, and opens the passage on an ayah (2:255). The passage itself, with the
/// ones before and after it, is the Verse screen's (tafsir.dart).
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../app.dart';
import '../content.dart';
import '../lookup.dart';
import '../search.dart';
import '../settings.dart';
import '../surah_art.dart';
import '../surah_list.dart' show surahsFor;
import '../tafsir.dart';
import '../verse.dart';
import 'titles.dart';

class TafsirBookScreen extends StatefulWidget {
  const TafsirBookScreen({super.key, required this.content, required this.db, required this.edition});
  final Content content;
  final Database db;
  final TafsirEdition edition;

  @override
  State<TafsirBookScreen> createState() => _TafsirBookScreenState();
}

class _TafsirBookScreenState extends State<TafsirBookScreen> {
  TafsirPlace? _intro;
  Map<int, TafsirPlace>? _starts;
  String _query = '';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final intro = await tafsirWorkIntro(widget.db, widget.edition.id);
    final starts = await tafsirSurahStarts(widget.db, widget.edition.id);
    if (!mounted) return;
    setState(() {
      _intro = intro;
      _starts = {for (final s in starts) s.surah: s};
    });
  }

  Future<void> _open(TafsirPassage? p) async {
    if (!mounted) return;
    if (p == null) {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(const SnackBar(content: Text('There is no such ayah.', textDirection: TextDirection.ltr)));
      return;
    }
    final content = widget.content;
    await Navigator.of(context).push(
      SlideFromRight(
        (_) => TafsirScreen(
          db: widget.db,
          edition: widget.edition,
          passage: p,
          onWord: lookupIn(content),
          onAyah: (context, s, a) =>
              Navigator.of(context).push(SlideFromRight((_) => VerseScreen(content: content, surah: s, ayah: a))),
        ),
      ),
    );
  }

  Future<void> _openPlace(TafsirPlace p) async => _open(await tafsirPassage(widget.db, widget.edition.id, p.place));

  Future<void> _submit(String raw) async {
    final q = Query.parse(raw);
    if (q is VerseQuery) {
      await _open((await tafsirFor(widget.db, q.surah, q.ayah))[widget.edition.id]?.first);
      return;
    }
    final found = _shown(q);
    if (raw.trim().isNotEmpty && found.length == 1) await _openPlace(_starts![found.single.id]!);
  }

  List<Surah> _shown(Query q) => [
    for (final s in surahsFor(widget.content.surahs, q))
      if (_starts?.containsKey(s.id) ?? false) s,
  ];

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    final e = widget.edition;
    final ar = bookTitlesAr[e.work] ?? '';
    final searching = _query.trim().isNotEmpty;
    final surahs = _shown(Query.parse(_query));
    final intro = _intro;
    final top = [
      if (!searching)
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (ar.isNotEmpty)
                Text.rich(
                  libraryArabic(
                    ar,
                    TextStyle(fontSize: 26 * Settings.of(context).arabicScale, height: 1.6, color: pal.accent),
                  ),
                  textDirection: TextDirection.rtl,
                ),
              Text(e.title, textDirection: TextDirection.ltr, textAlign: TextAlign.left, style: theme.bodyMedium),
              Text(e.print, textDirection: TextDirection.ltr, textAlign: TextAlign.left, style: theme.bodySmall),
            ],
          ),
        ),
      if (!searching && intro != null)
        ListTile(
          key: const ValueKey('tafsir_book_intro'),
          leading: Icon(Icons.menu_book_outlined, color: pal.accent),
          title: const Text("The author's introduction", textDirection: TextDirection.ltr, textAlign: TextAlign.left),
          subtitle: intro.firstPage == null
              ? null
              : Text(
                  tafsirPage(intro.firstPage!),
                  textDirection: TextDirection.ltr,
                  textAlign: TextAlign.left,
                  style: theme.bodySmall,
                ),
          onTap: () => _openPlace(intro),
        ),
    ];
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Text(e.author, textDirection: TextDirection.ltr),
        actions: closeAction(context),
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(60),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 8),
            child: TextField(
              key: const ValueKey('tafsir_book_search'),
              textInputAction: TextInputAction.go,
              decoration: const InputDecoration(
                hint: Text('2:255  \u00B7  surah name', textDirection: TextDirection.ltr),
                prefixIcon: Icon(Icons.search),
                isDense: true,
                border: OutlineInputBorder(),
              ),
              onChanged: (v) => setState(() => _query = v),
              onSubmitted: _submit,
            ),
          ),
        ),
      ),
      body: _starts == null
          ? const Center(child: CircularProgressIndicator())
          : ListView.builder(
              key: const ValueKey('tafsir_book'),
              itemCount: top.length + surahs.length,
              itemBuilder: (context, i) {
                if (i < top.length) return top[i];
                final s = surahs[i - top.length];
                final at = _starts![s.id]!;
                return InkWell(
                  key: ValueKey('tafsir_book_${s.id}'),
                  onTap: () => _openPlace(at),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                    child: Row(
                      children: [
                        SurahNumber(s.id),
                        const SizedBox(width: 14),
                        SurahName(s.id, s.nameAr, size: 40),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            [s.nameLatin, if (at.firstPage != null) tafsirPage(at.firstPage!)].join('\n'),
                            textDirection: TextDirection.ltr,
                            textAlign: TextAlign.left,
                            style: theme.bodySmall?.copyWith(height: 1.35),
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
