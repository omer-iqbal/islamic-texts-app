/// The "Verified" badge and the menu of one passage (design: code/docs/reviewed-edits.md): a translation
/// of an ayah, which is verified together with its notes; one of those notes; or a tafsir's passage.
library;

export 'edge_taps.dart';

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../notes/editions.dart' show noteMarker;
import '../notes/verse_groups.dart';
import '../settings.dart';
import '../words/match_screen.dart';
import '../words/word_tags.dart';
import 'edge_taps.dart';
import 'editor.dart';
import 'overlay.dart';
import 'verifier.dart';

/// A small "Verified" mark (with the printed copy on a tap), or "Edited" for a waiting correction.
class PassageBadge extends StatelessWidget {
  const PassageBadge(this.state, {super.key, this.covers = ''});
  final PassageState state;

  /// What was verified with the passage (' with its notes'), for the message.
  final String covers;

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
              'Verified$covers${v.by.isEmpty ? '' : ' by ${v.by}'} against ${v.print.isEmpty ? 'a printed copy' : v.print}, '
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
    this.verse,
    this._place,
    this.print = '',
    this.page,
    this.groups,
  });
  final String kind, editionId, text, title, part;
  final int surah, ayah;

  /// Where it is: '2:255', or a tafsir's passage ('2:1-5').
  String get place => _place ?? '$surah:$ayah';
  final String? _place;

  /// Of a note: the verse it was opened from. The verse's verification covers it.
  final VerseOfNote? verse;

  /// The edition's own print, when the source names it: suggested as the printed copy.
  final String print;

  /// The page of its print on which it starts ('305', or '3:5' with a volume), checked with the passage; the app's
  /// own, without the reader's waiting correction. '': not known yet, for the reader to say.
  final String? page;

  /// The surah's verses that the translation's print sets together, checked with the passage too; the app's own.
  final SurahGroups? groups;

  /// Whether verifying it covers notes: a translation with note markers.
  bool get withNotes => kind == translationKind && noteMarker.hasMatch(text);
  String get covers => withNotes
      ? ' with its notes'
      : verse != null
      ? ' with its verse'
      : '';
  final bool rtl, urdu;

  /// The ayah's Arabic words (position, text), for matching a translation to them; null: not offered.
  final List<(int, String)>? arabic;
  final String arabicFont;
}

/// The header line of a passage: its label, its page and group of verses in the print, its badges, and its menu.
class PassageHeader extends StatelessWidget {
  const PassageHeader({super.key, required this.passage, this.label, this.others = const []});
  final Passage passage;
  final Widget? label;

  /// The other translations of the same ayah on the screen, to match words in all at once.
  final List<Passage> others;

  @override
  Widget build(BuildContext context) {
    final edits = Edits.current;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) {
        final p = passage;
        final verse = p.verse;
        final state = verse == null
            ? edits.stateAt(p.kind, p.editionId, p.place, p.part)
            : edits.noteState(p.editionId, p.place, p.part, verse);
        final mine = edits.waitingAt(p.kind, p.editionId, p.place, p.part)?.shown?.contains('<') ?? false;
        final style = Theme.of(context).textTheme.labelMedium;
        // A commentary's pages stand under its name.
        final page = p.kind == tafsirKind ? null : edits.pageAt(p.editionId, p.place, p.page, p.part);
        final groups = p.groups == null ? null : edits.groupsOf(p.editionId, p.groups!);
        // The menu sits beside the label's first line; its dots line up with the text's right edge.
        return Row(
          textDirection: TextDirection.ltr,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              // Each in the middle of its line: the badges are set smaller, with an icon.
              child: Wrap(
                textDirection: TextDirection.ltr,
                crossAxisAlignment: WrapCrossAlignment.center,
                spacing: 8,
                children: [
                  ?label,
                  if (page != null && page.isNotEmpty)
                    Text(
                      page.contains(':') ? 'vol. ${page.replaceFirst(':', ', p. ')}' : 'p. $page',
                      key: ValueKey('print_page_${p.editionId}_${p.place}${p.part.isEmpty ? '' : '_${p.part}'}'),
                      textDirection: TextDirection.ltr,
                      style: style,
                    ),
                  if (groups?.of(p.ayah) case (final first, final last))
                    Text(
                      first == last ? 'verse $first' : 'verses $first\u2013$last',
                      key: ValueKey('verse_group_${p.editionId}_${p.place}'),
                      textDirection: TextDirection.ltr,
                      style: style,
                    ),
                  PassageBadge(state, covers: p.covers),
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
    final waiting = edits.waitingAt(p.kind, p.editionId, p.place, p.part);
    // A commentary is verified, not corrected here; a note is corrected, and verified with its verse.
    final canCorrect = p.kind != tafsirKind, canVerify = p.verse == null;
    bool open(Passage x) => edits.stateAt(x.kind, x.editionId, x.place).verified == null;
    return SizedBox.fromSize(
      size: MenuDots.size,
      child: PopupMenuButton<String>(
        key: ValueKey('passage_menu_${p.kind}_${p.editionId}_${p.place}_${p.part}'),
        padding: EdgeInsets.zero,
        tooltip: !canCorrect
            ? 'Verify'
            : canVerify
            ? 'Edit or verify'
            : 'Edit',
        child: const MenuDots(),
        onSelected: (choice) async {
          switch (choice) {
            case 'edit':
              await Navigator.of(context).push(SlideFromRight((_) => EditorScreen(passage: p)));
            case 'match':
              await Navigator.of(context).push(SlideFromRight((_) => MatchScreen(passages: [p])));
            case 'match_all':
              await Navigator.of(context).push(SlideFromRight((_) => MatchScreen(passages: [p, ...others])));
            case 'page':
              final shown = edits.pageAt(p.editionId, p.place, p.page, p.part)!;
              final page = await askPage(context, shown, of: p.title);
              if (page != null) await edits.savePage(p.editionId, p.place, part: p.part, base: p.page!, page: page);
            case 'group':
              await correctGroup(context, p);
            case 'verify':
              await verifyPassages(context, [p]);
            case 'verify_all':
              await verifyPassages(context, [
                for (final x in [p, ...others])
                  if (open(x)) x,
              ]);
            case 'unverify':
              await edits.unverify(p.kind, p.editionId, p.place);
            case 'print':
              final now = await edits.printFor(p.editionId);
              if (!context.mounted) return;
              final print = await askPrint(context, now.isEmpty ? p.print : now, of: p.title) ?? '';
              if (print.isNotEmpty) await edits.setPrint(p.editionId, print);
            case 'undo':
              await edits.undo(p.kind, p.editionId, p.place, p.part);
          }
        },
        itemBuilder: (context) => [
          if (canCorrect) PopupMenuItem(value: 'edit', child: menuItem('Edit the text')),
          if (p.kind == translationKind && p.arabic != null)
            PopupMenuItem(value: 'match', child: menuItem('Match words')),
          if (p.kind == translationKind && p.arabic != null && others.isNotEmpty)
            PopupMenuItem(value: 'match_all', child: menuItem('Match words in all translations')),
          if (p.page != null)
            PopupMenuItem(
              value: 'page',
              child: menuItem(p.page!.isEmpty ? 'Set the page number' : 'Correct the page number'),
            ),
          if (p.groups != null) PopupMenuItem(value: 'group', child: menuItem('Correct the group of verses')),
          if (canVerify && !(waiting?.verified ?? false))
            PopupMenuItem(value: 'verify', child: menuItem(verifyLabel(p))),
          if (canVerify && others.any(open))
            PopupMenuItem(value: 'verify_all', child: menuItem('Verified, all translations here')),
          if (canVerify && waiting != null && waiting.verified)
            PopupMenuItem(value: 'unverify', child: menuItem('Not verified')),
          if (!canCorrect) PopupMenuItem(value: 'print', child: menuItem('Name the printed copy')),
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

/// A passage menu's three dots, at the end of the header line's first 20 points. The part that reacts to a tap
/// is larger ([size]), and [EdgeTaps] adds the page's margin beside it.
class MenuDots extends StatelessWidget {
  const MenuDots({super.key});

  static const size = Size(44, 28);

  // The glyph's dots are 9 points inside its right side: moved out so they meet the text's edge.
  @override
  Widget build(BuildContext context) => Transform.translate(
    offset: const Offset(9, 1),
    child: const Align(alignment: Alignment.topRight, child: Icon(Icons.more_vert, size: 18)),
  );
}

/// A menu line, left to right in the right-to-left app (each the same width, so all start at the left).
Widget menuItem(String text) => SizedBox(
  width: 220,
  child: Text(text, textDirection: TextDirection.ltr, textAlign: TextAlign.left),
);

/// What the menu and the button that verify a passage say.
String verifyLabel(Passage p) => p.withNotes ? 'Verified with its notes' : 'Verified against the print';

/// The verification at the end of a long passage, where its reading ends: a button, or the badge once it
/// is verified.
class VerifyAtEnd extends StatelessWidget {
  const VerifyAtEnd(this.passage, {super.key});
  final Passage passage;

  @override
  Widget build(BuildContext context) {
    final edits = Edits.current, p = passage;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) {
        final state = edits.stateAt(p.kind, p.editionId, p.place, p.part);
        if (state.verified != null) return Center(child: PassageBadge(state, covers: p.covers));
        if (!edits.canEdit) return const SizedBox.shrink();
        return Center(
          child: OutlinedButton.icon(
            key: const ValueKey('verify_at_end'),
            onPressed: () => verifyPassages(context, [p]),
            icon: const Icon(Icons.verified_outlined, size: 18),
            label: Text(verifyLabel(p), textDirection: TextDirection.ltr),
          ),
        );
      },
    );
  }
}

/// Records that each passage, as shown, matches its printed copy. The copy is asked for once per
/// edition, then remembered; if the reader leaves a question unanswered, nothing is recorded.
/// With [undo], the message offers to take the marks back.
Future<void> verifyPassages(BuildContext context, List<Passage> passages, {bool undo = false}) async {
  final edits = Edits.current;
  if (!await ensureVerifier(context)) return;
  final checked = <VerifiedPassage>[];
  final prints = <String, String>{};
  for (final p in passages) {
    var print = prints[p.editionId] ?? await edits.printFor(p.editionId);
    if (print.isEmpty) {
      if (!context.mounted) return;
      print = await askPrint(context, p.print, of: p.title) ?? '';
      if (print.isEmpty) return;
    }
    prints[p.editionId] = print;
    checked.add((kind: p.kind, editionId: p.editionId, place: p.place, text: p.text, print: print));
  }
  if (checked.isEmpty) return;
  await edits.verify(checked);
  if (!context.mounted) return;
  final by = 'by ${edits.verifier?.name ?? ''}';
  final places = {for (final p in passages) p.place}.length;
  final said = checked.length == 1
      ? 'Verified${passages.single.covers} $by against ${checked.single.print}'
      : places == 1
      ? '${checked.length} translations verified $by'
      : prints.length == 1
      ? '$places verses verified $by against ${prints.values.single}'
      : '$places verses of ${prints.length} translations verified $by';
  ScaffoldMessenger.of(context).showSnackBar(
    SnackBar(
      content: Text(said, textDirection: TextDirection.ltr),
      persist: false, // with a button it would stay until it is tapped
      duration: Duration(seconds: undo ? 6 : 4),
      action: undo ? SnackBarAction(label: 'Undo', onPressed: () => edits.unverifyAll(checked)) : null,
    ),
  );
}

/// Asks for the page of the print on which [of] starts, now [current] ('305', or '3:5' with a volume). Null: left as
/// it was.
Future<String?> askPage(BuildContext context, String current, {String of = ''}) =>
    showDialog<String>(context: context, builder: (context) => _PageDialog(current, of));

class _PageDialog extends StatefulWidget {
  const _PageDialog(this.current, this.of);
  final String current, of;

  @override
  State<_PageDialog> createState() => _PageDialogState();
}

class _PageDialogState extends State<_PageDialog> {
  late final _split = widget.current.lastIndexOf(':');
  late final _page = TextEditingController(text: widget.current.substring(_split + 1));
  late final _volume = TextEditingController(text: _split < 0 ? '' : widget.current.substring(0, _split));

  @override
  void dispose() {
    _page.dispose();
    _volume.dispose();
    super.dispose();
  }

  /// The page as it is stored; null while a number is missing. A volume may be a word (an introduction's).
  String? get _value {
    final page = int.tryParse(_page.text.trim()), volume = _volume.text.trim();
    if (page == null || page < 1 || (_split >= 0 && (volume.isEmpty || volume.contains(RegExp(r'[:\s]'))))) return null;
    return _split < 0 ? '$page' : '$volume:$page';
  }

  void _done() {
    if (_value case final v?) Navigator.of(context).pop(v == widget.current ? null : v);
  }

  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: AlertDialog(
      title: const Text('Page in the print'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(widget.of),
          const SizedBox(height: 8),
          Row(
            children: [
              if (_split >= 0) ...[
                Expanded(
                  child: TextField(
                    key: const ValueKey('page_volume'),
                    controller: _volume,
                    decoration: const InputDecoration(labelText: 'Volume'),
                    onChanged: (_) => setState(() {}),
                  ),
                ),
                const SizedBox(width: 16),
              ],
              Expanded(
                child: TextField(
                  key: const ValueKey('page_field'),
                  controller: _page,
                  autofocus: true,
                  keyboardType: TextInputType.number,
                  textInputAction: TextInputAction.done,
                  decoration: const InputDecoration(labelText: 'Starting page'),
                  onChanged: (_) => setState(() {}),
                  onSubmitted: (_) => _done(),
                ),
              ),
            ],
          ),
        ],
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton(
          key: const ValueKey('page_save'),
          onPressed: _value == null ? null : _done,
          child: const Text('Save'),
        ),
      ],
    ),
  );
}

/// Asks for the group of verses that [p], a verse of a translation with groups, is in, and saves it.
Future<void> correctGroup(BuildContext context, Passage p) async {
  final edits = Edits.current;
  final group = await askGroup(context, edits.groupsOf(p.editionId, p.groups!), p.ayah, of: p.title);
  if (group != null) await edits.saveGroup(p.editionId, p.groups!, group.$1, group.$2);
}

/// Asks which verses the print sets as one text with verse [ayah]; now those of [shown]. Null: left as it was.
Future<(int, int)?> askGroup(BuildContext context, SurahGroups shown, int ayah, {String of = ''}) =>
    showDialog<(int, int)>(context: context, builder: (context) => _GroupDialog(shown, ayah, of));

class _GroupDialog extends StatefulWidget {
  const _GroupDialog(this.shown, this.ayah, this.of);
  final SurahGroups shown;
  final int ayah;
  final String of;

  @override
  State<_GroupDialog> createState() => _GroupDialogState();
}

class _GroupDialogState extends State<_GroupDialog> {
  late final _now = widget.shown.of(widget.ayah);
  late final _first = TextEditingController(text: '${_now.$1}'), _last = TextEditingController(text: '${_now.$2}');

  @override
  void dispose() {
    _first.dispose();
    _last.dispose();
    super.dispose();
  }

  /// The group; null while it is not one of the surah's that holds the verse.
  (int, int)? get _value {
    final first = int.tryParse(_first.text.trim()), last = int.tryParse(_last.text.trim());
    if (first == null || last == null || first < 1 || last > widget.shown.ayahs) return null;
    return first <= widget.ayah && widget.ayah <= last ? (first, last) : null;
  }

  void _done() {
    if (_value case final v?) Navigator.of(context).pop(v == _now ? null : v);
  }

  Widget _field(String key, String label, TextEditingController text) => Expanded(
    child: TextField(
      key: ValueKey(key),
      controller: text,
      keyboardType: TextInputType.number,
      decoration: InputDecoration(labelText: label),
      onChanged: (_) => setState(() {}),
      onSubmitted: (_) => _done(),
    ),
  );

  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: AlertDialog(
      title: const Text('Verses set together'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(widget.of),
          const SizedBox(height: 8),
          Row(
            children: [
              _field('group_first', 'First verse', _first),
              const SizedBox(width: 16),
              _field('group_last', 'Last verse', _last),
            ],
          ),
        ],
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton(
          key: const ValueKey('group_save'),
          onPressed: _value == null ? null : _done,
          child: const Text('Save'),
        ),
      ],
    ),
  );
}

/// Asks for the printed copy (publisher and year, or a scan's address) that [of] is checked against.
Future<String?> askPrint(BuildContext context, String current, {String of = ''}) {
  final c = TextEditingController(text: current);
  return showDialog<String>(
    context: context,
    builder: (context) => Directionality(
      textDirection: TextDirection.ltr,
      child: AlertDialog(
        title: const Text('Printed copy'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (of.isNotEmpty) Text(of, key: const ValueKey('print_of')),
            TextField(
              key: const ValueKey('print_field'),
              controller: c,
              autofocus: true,
              maxLines: null,
              textInputAction: TextInputAction.done,
              decoration: const InputDecoration(hintText: 'Publisher and year, or the scan you read'),
              onSubmitted: (v) => Navigator.of(context).pop(v.trim()),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.of(context).pop(c.text.trim()), child: const Text('OK')),
        ],
      ),
    ),
  );
}
