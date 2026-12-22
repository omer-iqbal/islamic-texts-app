/// The "Verified" badge and the menu of one passage (design: code/docs/reviewed-edits.md).
library;

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../settings.dart';
import '../words/match_screen.dart';
import '../words/word_tags.dart';
import 'editor.dart';
import 'overlay.dart';
import 'verifier.dart';

/// A small "Verified" mark (with the printed copy on a tap), or "Edited" for a waiting correction.
class PassageBadge extends StatelessWidget {
  const PassageBadge(this.state, {super.key});
  final PassageState state;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final style = Theme.of(context).textTheme.labelSmall;
    final v = state.verified;
    if (v == null) {
      if (!state.edited) return const SizedBox.shrink();
      return Text(
        'Edited',
        textDirection: TextDirection.ltr,
        style: style?.copyWith(color: pal.ink.withAlpha(150)),
      );
    }
    return InkWell(
      key: const ValueKey('verified_badge'),
      borderRadius: BorderRadius.circular(6),
      onTap: () => ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            [
              'Verified${v.by.isEmpty ? '' : ' by ${v.by}'} against ${v.print.isEmpty ? 'a printed copy' : v.print}, '
                  '${v.date}',
              if (state.edited) 'with a correction',
              if (v.waiting) 'on this phone, not yet in the app\'s text',
            ].join(' · '),
            textDirection: TextDirection.ltr,
          ),
        ),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          textDirection: TextDirection.ltr,
          children: [
            Icon(Icons.verified_outlined, size: 14, color: pal.accent),
            const SizedBox(width: 3),
            Text(
              'Verified',
              textDirection: TextDirection.ltr,
              style: style?.copyWith(color: pal.accent),
            ),
          ],
        ),
      ),
    );
  }
}

/// "Words 3/7" beside a translation whose words are matched to the Arabic (all of them: in the
/// accent colour), so that a started matching is seen at a glance. A tap says more.
class WordsBadge extends StatelessWidget {
  const WordsBadge(this.passage, {super.key, this.waiting = false});
  final Passage passage;

  /// The matching is the reader's, on this phone, not yet in the app's text.
  final bool waiting;

  @override
  Widget build(BuildContext context) {
    final arabic = passage.arabic;
    if (passage.kind != translationKind || arabic == null || !passage.text.contains('<')) {
      return const SizedBox.shrink();
    }
    final all = {for (final (n, _) in arabic) n};
    final done = TaggedText.parse(passage.text).matched.intersection(all);
    if (done.isEmpty) return const SizedBox.shrink();
    final pal = Palette.of(context);
    final colour = done.length == all.length ? pal.accent : pal.ink.withAlpha(150);
    return InkWell(
      key: const ValueKey('words_badge'),
      borderRadius: BorderRadius.circular(6),
      onTap: () => ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            [
              '${done.length} of ${all.length} Arabic words matched',
              if (waiting) 'on this phone, not yet in the app\'s text',
            ].join(' · '),
            textDirection: TextDirection.ltr,
          ),
        ),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          textDirection: TextDirection.ltr,
          children: [
            Icon(Icons.link, size: 14, color: colour),
            const SizedBox(width: 3),
            Text(
              'Words ${done.length}/${all.length}',
              textDirection: TextDirection.ltr,
              style: Theme.of(context).textTheme.labelSmall?.copyWith(color: colour),
            ),
          ],
        ),
      ),
    );
  }
}

/// What a passage's menu needs to know.
class Passage {
  const Passage({
    required this.kind,
    required this.editionId,
    required this.surah,
    required this.ayah,
    required this.text,
    required this.title,
    this.part = '',
    this.rtl = false,
    this.urdu = false,
    this.arabic,
    this.arabicFont = 'Hafs',
  });
  final String kind, editionId, text, title, part;
  final int surah, ayah;
  final bool rtl, urdu;

  /// The ayah's Arabic words (position, text), for matching a translation to them; null: not offered.
  final List<(int, String)>? arabic;
  final String arabicFont;
}

/// The header line of a passage: its label, its badge, and its menu.
class PassageHeader extends StatelessWidget {
  const PassageHeader({super.key, required this.passage, required this.label, this.others = const []});
  final Passage passage;
  final Widget label;

  /// The other translations of the same ayah on the screen, to match words in all at once.
  final List<Passage> others;

  @override
  Widget build(BuildContext context) {
    final edits = Edits.current;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) {
        final p = passage;
        final state = edits.state(p.kind, p.editionId, p.surah, p.ayah, p.part);
        final mine = edits.waiting(p.kind, p.editionId, p.surah, p.ayah, p.part)?.shown?.contains('<') ?? false;
        // The menu sits beside the label's first line; its dots line up with the text's right edge.
        return Row(
          textDirection: TextDirection.ltr,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Row(
                textDirection: TextDirection.ltr,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Flexible(child: label),
                  const SizedBox(width: 6),
                  PassageBadge(state),
                  WordsBadge(p, waiting: mine),
                ],
              ),
            ),
            if (edits.canEdit) PassageMenu(passage: p, state: state, others: others),
          ],
        );
      },
    );
  }
}

class PassageMenu extends StatelessWidget {
  const PassageMenu({super.key, required this.passage, required this.state, this.others = const []});
  final Passage passage;
  final PassageState state;

  /// See [PassageHeader.others].
  final List<Passage> others;

  @override
  Widget build(BuildContext context) {
    final p = passage;
    final edits = Edits.current;
    final waiting = edits.waiting(p.kind, p.editionId, p.surah, p.ayah, p.part);
    return SizedBox(
      height: 20,
      width: 28,
      child: PopupMenuButton<String>(
        key: ValueKey('passage_menu_${p.kind}_${p.editionId}_${p.surah}:${p.ayah}_${p.part}'),
        padding: EdgeInsets.zero,
        tooltip: 'Edit or verify',
        child: const MenuDots(),
        onSelected: (choice) async {
          switch (choice) {
            case 'edit':
              await Navigator.of(context).push(SlideFromRight((_) => EditorScreen(passage: p)));
            case 'match':
              await Navigator.of(context).push(SlideFromRight((_) => MatchScreen(passages: [p])));
            case 'match_all':
              await Navigator.of(context).push(SlideFromRight((_) => MatchScreen(passages: [p, ...others])));
            case 'verify':
              await verifyPassage(context, p);
            case 'unverify':
              await edits.save(p.kind, p.editionId, p.surah, p.ayah, part: p.part, base: p.text, text: waiting?.text);
            case 'undo':
              await edits.undo(p.kind, p.editionId, p.surah, p.ayah, p.part);
          }
        },
        itemBuilder: (context) => [
          PopupMenuItem(value: 'edit', child: menuItem('Edit the text')),
          if (p.kind == translationKind && p.arabic != null)
            PopupMenuItem(value: 'match', child: menuItem('Match words')),
          if (p.kind == translationKind && p.arabic != null && others.isNotEmpty)
            PopupMenuItem(value: 'match_all', child: menuItem('Match words in all translations')),
          if (!(waiting?.verified ?? false))
            PopupMenuItem(value: 'verify', child: menuItem('Verified against the print')),
          if (waiting != null && waiting.verified) PopupMenuItem(value: 'unverify', child: menuItem('Not verified')),
          if (waiting != null && waiting.changesText)
            PopupMenuItem(
              value: 'undo',
              child: menuItem(waiting.onlyMatches ? 'Undo my word matching' : 'Undo my correction'),
            ),
        ],
      ),
    );
  }
}

/// A passage menu's three dots, in a 28 x 20 box at the end of the header line.
class MenuDots extends StatelessWidget {
  const MenuDots({super.key});

  // The glyph's dots are 9 points inside its right side: moved out so they meet the text's edge.
  @override
  Widget build(BuildContext context) => Transform.translate(
    offset: const Offset(9, 0),
    child: const Align(alignment: Alignment.centerRight, child: Icon(Icons.more_vert, size: 18)),
  );
}

/// A menu line, left to right in the right-to-left app (each the same width, so all start at the left).
Widget menuItem(String text) => SizedBox(
  width: 220,
  child: Text(text, textDirection: TextDirection.ltr, textAlign: TextAlign.left),
);

/// Records that the passage as shown matches the printed copy. The copy is asked
/// for once per edition, then remembered.
Future<void> verifyPassage(BuildContext context, Passage p) async {
  final edits = Edits.current;
  if (!await ensureVerifier(context)) return;
  var print = await edits.printFor(p.editionId);
  if (print.isEmpty) {
    if (!context.mounted) return;
    print = await askPrint(context, print) ?? '';
    if (print.isEmpty) return;
  }
  await edits.save(
    p.kind,
    p.editionId,
    p.surah,
    p.ayah,
    part: p.part,
    base: p.text,
    text: p.text,
    verified: true,
    print: print,
  );
  if (!context.mounted) return;
  ScaffoldMessenger.of(context).showSnackBar(
    SnackBar(
      content: Text('Verified by ${edits.verifier?.name ?? ''} against $print', textDirection: TextDirection.ltr),
    ),
  );
}

/// Asks for the printed copy (publisher and year, or a scan's address).
Future<String?> askPrint(BuildContext context, String current) {
  final c = TextEditingController(text: current);
  return showDialog<String>(
    context: context,
    builder: (context) => Directionality(
      textDirection: TextDirection.ltr,
      child: AlertDialog(
        title: const Text('Printed copy'),
        content: TextField(
          key: const ValueKey('print_field'),
          controller: c,
          autofocus: true,
          decoration: const InputDecoration(hintText: 'Publisher and year, or the scan you read'),
          onSubmitted: (v) => Navigator.of(context).pop(v.trim()),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.of(context).pop(c.text.trim()), child: const Text('OK')),
        ],
      ),
    ),
  );
}
