/// The commentary of a translation whose print comments on each group of verses, Wahiduddin Khan's (the user,
/// 2026-12-30): under a group's translation, a link for each comment on it, which opens the comment in a sheet, as a
/// note opens. A comment has its own page and its own Verified mark, apart from the translation's.
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../edits/label.dart';
import '../edits/overlay.dart';
import '../pinch.dart';
import '../settings.dart';
import '../tafsir.dart';
import 'divisions.dart';

/// Each translation's own commentary: its edition in the tafsir database.
const printedCommentaries = {
  'en.wahiduddin-khan-goodword-2016': 'tazkirulquran-en-goodword-2016',
  'ur.wahiduddin-khan-goodword-2023': 'tazkirulquran-ur-goodword-2023',
};

/// Where the ruku view finds the comments.
class CommentarySource {
  const CommentarySource(this.db, {this.editions = printedCommentaries, this.onAyah});

  /// The tafsir database; null in a build without one.
  final Future<Database?> Function() db;

  /// The commentary's edition, by the translation's.
  final Map<String, String> editions;

  /// Opens an ayah that a comment quotes.
  final AyahOpener? onAyah;

  /// The comments on [ayahs] in the commentary of each of [translations] that has one.
  Future<Comments> on(List<ContextAyah> ayahs, List<String> translations) async {
    final db = await this.db();
    final out = <String, List<TafsirPassage>>{};
    if (db == null) return out;
    for (final id in translations) {
      final edition = editions[id];
      if (edition == null) continue;
      for (final surah in {for (final a in ayahs) a.surah}) {
        final of = [
          for (final a in ayahs)
            if (a.surah == surah) a.ayah,
        ];
        (out[id] ??= []).addAll(await tafsirOnAyahs(db, edition, surah, of.first, of.last));
      }
    }
    return out;
  }

  /// Opens [comment] in a sheet over the screen.
  Future<void> open(BuildContext context, TafsirPassage comment) async {
    final db = await this.db();
    final edition = db == null ? null : (await tafsirEditions(db)).where((e) => e.id == comment.editionId).firstOrNull;
    if (edition == null || !context.mounted) return;
    await showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (context) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.6,
        maxChildSize: 0.92,
        builder: (context, scroll) => PinchTextSize(
          child: EdgeTaps(
            // Its own messages: the screen's would show under the sheet.
            child: ScaffoldMessenger(
              child: Scaffold(
                backgroundColor: Colors.transparent,
                body: _CommentSheet(edition: edition, comment: comment, scroll: scroll, onAyah: onAyah),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// The comments on the verses of a unit, by translation.
typedef Comments = Map<String, List<TafsirPassage>>;

/// 'verse 6', 'verses 1–5'.
String _verses(TafsirPassage p) =>
    p.firstAyah == p.lastAyah ? 'verse ${p.firstAyah}' : 'verses ${p.firstAyah}\u2013${p.lastAyah}';

/// The links to the comments on [verses], one group: a comment can be on more verses than the group, and a group can
/// have several comments, so each link says its verses.
class CommentLinks extends StatelessWidget {
  const CommentLinks({
    super.key,
    required this.verses,
    required this.comments,
    required this.onOpen,
    this.language = '',
  });
  final List<ContextAyah> verses;

  /// The unit's comments; null while they are read, when the place of one link is kept.
  final List<TafsirPassage>? comments;
  final void Function(TafsirPassage) onOpen;

  /// 'English', 'Urdu': said when the page has comments in both.
  final String language;

  static const _height = 36.0;

  @override
  Widget build(BuildContext context) {
    final all = comments;
    if (all == null) return const SizedBox(height: _height);
    final accent = Palette.of(context).accent;
    final style = Theme.of(context).textTheme.labelMedium?.copyWith(color: accent);
    final edits = Edits.current;
    final first = verses.first, last = verses.last;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final p in all)
            if (p.surah == first.surah && p.firstAyah <= last.ayah && p.lastAyah >= first.ayah)
              InkWell(
                key: ValueKey('cx_comment_${p.editionId}_${p.place}'),
                borderRadius: BorderRadius.circular(6),
                onTap: () => onOpen(p),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(minHeight: _height),
                  child: Row(
                    textDirection: TextDirection.ltr,
                    children: [
                      Icon(Icons.menu_book_outlined, size: 16, color: accent),
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          [
                            '${language.isEmpty ? 'Commentary' : '$language commentary'} on ${_verses(p)}',
                            if (p.pages.isNotEmpty) p.pages,
                          ].join(' \u00B7 '),
                          textDirection: TextDirection.ltr,
                          style: style,
                        ),
                      ),
                      if (edits.stateAt(tafsirKind, p.editionId, p.place).verified != null) ...[
                        const SizedBox(width: 6),
                        Icon(Icons.verified_outlined, size: 14, color: accent, semanticLabel: 'Verified'),
                      ],
                    ],
                  ),
                ),
              ),
        ],
      ),
    );
  }
}

class _CommentSheet extends StatelessWidget {
  const _CommentSheet({required this.edition, required this.comment, required this.scroll, this.onAyah});
  final TafsirEdition edition;
  final TafsirPassage comment;
  final ScrollController scroll;
  final AyahOpener? onAyah;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    final p = comment, passage = p.passageOf(edition);
    return CustomScrollView(
      key: const ValueKey('comment_sheet'),
      controller: scroll,
      slivers: [
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
          sliver: SliverList.list(
            children: [
              Text('Commentary  \u00B7  ${p.ayahs}', textDirection: TextDirection.ltr, style: theme.titleMedium),
              PassageHeader(
                passage: passage,
                label: Text(
                  '${edition.author} \u00B7 ${edition.title}',
                  textDirection: TextDirection.ltr,
                  style: theme.labelMedium?.copyWith(color: Palette.of(context).accent),
                ),
              ),
              ListenableBuilder(
                listenable: Edits.current,
                builder: (context, _) => Text(
                  p.pages,
                  key: const ValueKey('comment_pages'),
                  textDirection: TextDirection.ltr,
                  style: theme.labelMedium,
                ),
              ),
            ],
          ),
        ),
        p.html(context, edition, onAyah: onAyah),
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
          sliver: SliverToBoxAdapter(child: VerifyAtEnd(passage)),
        ),
      ],
    );
  }
}
