/// The surah's page, opened by a tap on a surah's name: the page view's title and the band where a
/// surah starts, and the ruku view's title and the name over a surah's first ayah. It gives the
/// surah's details, then what each tafsir work says before the surah's first ayah (its passage
/// 'S:intro', as stored in data/text/tafsir): a short one whole, a long one's opening paragraphs. A
/// tap on a work opens the whole passage, whose next passage is the comment on the first ayah.
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'app.dart';
import 'content.dart';
import 'lookup.dart';
import 'mushaf_choice/edition.dart';
import 'pinch.dart';
import 'settings.dart';
import 'shamela_text.dart';
import 'surah_art.dart';
import 'tafsir.dart';
import 'verse.dart';

/// Opens the page of [surah]. [edition]: the mushaf the reader came from, for an ayah opened from a
/// quotation; null for the one chosen in Settings.
///
/// The page names the surah only by its number: Meccan or Medinan, the number of ayahs and the start
/// page are left out, since the scholars differ on them and the app has no source to cite (the user,
/// 2026-12-23).
Future<void> openSurahIntro(BuildContext context, Content content, int surah, {MushafEdition? edition}) =>
    Navigator.of(context)
        .push(SlideFromRight((_) => SurahIntroScreen(content: content, surah: surah, edition: edition)));

/// How much of an introduction the page shows: its first [introLines] lines, the same for every
/// work, then "Read on" when there is more (the user, 2026-12-23).
const introLines = 12;

/// Enough of an introduction to fill [introLines] lines at any text size: whole paragraphs up to
/// [introLaidOut] characters (the first always), so a long introduction is not laid out whole. True
/// when paragraphs were left out.
const introLaidOut = 3000;
(List<String>, bool) introStart(String text) {
  final all = shamelaParagraphs(text);
  final shown = <String>[];
  var chars = 0;
  for (final p in all) {
    if (shown.isNotEmpty && chars + p.length > introLaidOut) break;
    shown.add(p);
    chars += p.length;
  }
  return (shown, shown.length < all.length);
}

class SurahIntroScreen extends StatefulWidget {
  const SurahIntroScreen({super.key, required this.content, required this.surah, this.edition});
  final Content content;
  final int surah;
  final MushafEdition? edition;

  @override
  State<SurahIntroScreen> createState() => _SurahIntroScreenState();
}

class _SurahIntroScreenState extends State<SurahIntroScreen> {
  Database? _db;
  List<TafsirEdition> _editions = const [];
  Map<String, TafsirPassage> _intros = const {};
  bool _loaded = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final db = await widget.content.tafsir();
    final editions = db == null ? const <TafsirEdition>[] : await tafsirEditions(db);
    final intros = db == null ? const <String, TafsirPassage>{} : await tafsirSurahIntros(db, widget.surah);
    if (!mounted) return;
    setState(() {
      _db = db;
      _editions = editions;
      _intros = intros;
      _loaded = true;
    });
  }

  void _open(TafsirEdition e, TafsirPassage p) {
    final content = widget.content;
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => TafsirScreen(
          db: _db!,
          edition: e,
          passage: p,
          onWord: lookupIn(content),
          onAyah: (context, s, a) => Navigator.of(context)
              .push(SlideFromRight((_) => VerseScreen(content: content, surah: s, ayah: a, edition: widget.edition))),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.content.surahs[widget.surah - 1];
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    final small = theme.bodySmall;
    final works = [
      for (final e in _editions)
        if (_intros[e.id] != null) e,
    ];
    return PinchTextSize(
      child: Scaffold(
        appBar: AppBar(
          title: Text(s.nameLatin, textDirection: TextDirection.ltr),
          actions: closeAction(context),
        ),
        // Left to right like the English in it; the Arabic sets its own direction.
        body: Directionality(
          textDirection: TextDirection.ltr,
          child: ListView(
            key: const ValueKey('surah_intro'),
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
            children: [
              Center(child: SurahName(s.id, s.nameAr, size: 48)),
              const SizedBox(height: 4),
              Text(s.nameEn, textAlign: TextAlign.center, style: theme.titleMedium),
              const SizedBox(height: 4),
              Text(
                'Surah ${s.id}',
                key: const ValueKey('surah_intro_facts'),
                textAlign: TextAlign.center,
                style: small,
              ),
              const SizedBox(height: 20),
              if (works.isNotEmpty)
                Text('Before the first ayah: the tafsir works', style: theme.labelMedium?.copyWith(color: pal.accent)),
              for (final e in works)
                _Intro(edition: e, passage: _intros[e.id]!, onOpen: () => _open(e, _intros[e.id]!)),
              if (_loaded && works.isEmpty)
                Text(
                  'No tafsir work in this build has an introduction to this surah.',
                  key: const ValueKey('surah_intro_none'),
                  style: small,
                ),
            ],
          ),
        ),
      ),
    );
  }
}

/// One work's introduction: its name and pages, then its opening paragraphs; a tap opens it whole.
class _Intro extends StatelessWidget {
  const _Intro({required this.edition, required this.passage, required this.onOpen});
  final TafsirEdition edition;
  final TafsirPassage passage;
  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final small = Theme.of(context).textTheme.bodySmall;
    final style = TextStyle(fontSize: size.arabicSize * 0.7, height: 1.9, color: pal.ink);
    final (shown, cut) = introStart(passage.text);
    return InkWell(
      key: ValueKey('surah_intro_${edition.id}'),
      onTap: onOpen,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 10),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${edition.author} \u00B7 ${edition.title}',
                    style: Theme.of(context).textTheme.titleSmall,
                  ),
                ),
                const Icon(Icons.chevron_right),
              ],
            ),
            if (passage.pages.isNotEmpty) Text(passage.pages, style: small),
            const SizedBox(height: 4),
            // The editors' footnotes were not imported (edition.json, left_out): their markers lead nowhere.
            LayoutBuilder(
              builder: (context, constraints) {
                final span = TextSpan(
                  children: [
                    for (final (i, p) in shown.indexed) ...[
                      if (i > 0) const TextSpan(text: '\n'),
                      shamelaSpan(p, style, pal.accent, markers: false),
                    ],
                  ],
                );
                // "Read on" when the lines shown are not the whole introduction.
                final painter = TextPainter(
                  text: span,
                  textDirection: TextDirection.rtl,
                  textScaler: MediaQuery.textScalerOf(context),
                  maxLines: introLines,
                )..layout(maxWidth: constraints.maxWidth);
                final more = cut || painter.didExceedMaxLines;
                painter.dispose();
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text.rich(
                      span,
                      key: ValueKey('surah_intro_text_${edition.id}'),
                      textDirection: TextDirection.rtl,
                      maxLines: introLines,
                      overflow: TextOverflow.ellipsis,
                    ),
                    if (more)
                      Text(
                        'Read on',
                        key: ValueKey('surah_intro_more_${edition.id}'),
                        style: small?.copyWith(color: pal.accent),
                      ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}
