import 'package:flutter/gestures.dart';
import 'package:flutter/rendering.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../edits/label.dart';
import '../edits/overlay.dart';
import '../notes/note_text.dart';
import '../notes/page_span.dart';
import '../settings.dart';
import '../urdu.dart';
import '../words/word_tags.dart';
import 'ayah_texts.dart';
import 'commentary.dart';
import 'divisions.dart';

/// How much of its colour the text of a verse keeps that belongs to the ruku before or after.
const _faint = 0.45;

/// The first of [ids] whose print sets verses together, where [ayahs] have its groups: the ruku view then shows
/// group by group. Null: ayah by ayah.
String? groupedBy(List<String> ids, List<ContextAyah> ayahs) =>
    ids.where((id) => ayahs.any((a) => a.groups[id] != null)).firstOrNull;

/// The first and the last ayah of [a]'s group in translation [id], with the reader's corrections.
(int, int) groupOf(ContextAyah a, String id) {
  final app = a.groups[id];
  return app == null ? (a.ayah, a.ayah) : Edits.current.groupsOf(id, app).of(a.ayah);
}

/// [ayahs], which follow each other, cut into the groups of translation [id].
List<List<ContextAyah>> cutIntoGroups(List<ContextAyah> ayahs, String id) {
  final out = <List<ContextAyah>>[];
  for (final a in ayahs) {
    if (out.isEmpty || out.last.last.surah != a.surah || groupOf(a, id).$1 == a.ayah) out.add([]);
    out.last.add(a);
  }
  return out;
}

/// The verses that translation [by] sets as one flowing text (the user, 2026-12-30): their Arabic, then their
/// translation as one paragraph, then the other translations verse by verse. A group that runs over the end of a ruku
/// is shown whole in both, the verses of the other ruku faint. A tap on a verse, in either text, opens it.
class GroupTile extends StatefulWidget {
  const GroupTile({
    super.key,
    required this.verses,
    required this.by,
    required this.ids,
    required this.translations,
    required this.passages,
    required this.db,
    required this.unitName,
    required this.isOutside,
    required this.isMarked,
    required this.onTap,
    this.commentary,
    this.comments,
  });
  final List<ContextAyah> verses;
  final String by;

  /// The translations chosen, [by] among them, in order.
  final List<String> ids;
  final Map<String, TranslationInfo> translations;
  final Map<ContextAyah, Map<String, Passage>> passages;
  final DatabaseExecutor db;

  /// 'ruku'.
  final String unitName;

  /// Whether a verse belongs to the unit before or after.
  final bool Function(ContextAyah) isOutside;
  final bool Function(ContextAyah) isMarked;
  final void Function(ContextAyah) onTap;

  /// Where the translations' commentaries are; null: no links to them.
  final CommentarySource? commentary;

  /// The unit's comments; null while they are read.
  final Comments? comments;

  @override
  State<GroupTile> createState() => GroupTileState();
}

class GroupTileState extends State<GroupTile> {
  final _arabic = GlobalKey();

  /// The taps, by ayah. They outlive a drawing: the first touch after a search takes the colour away, which draws the
  /// page again while the finger is still down.
  final _taps = <int, TapGestureRecognizer>{};

  TapGestureRecognizer _tapOf(int ayah) => _taps[ayah] ??= TapGestureRecognizer()
    ..onTap = () {
      final v = widget.verses.where((v) => v.ayah == ayah).firstOrNull;
      if (v != null) widget.onTap(v);
    };

  @override
  void dispose() {
    for (final t in _taps.values) {
      t.dispose();
    }
    super.dispose();
  }

  bool get _single => widget.verses.length == 1;

  static String _arabicOf(ContextAyah v) => '${v.words.join(' ')} ${v.end}';

  /// Scrolls to verse [ayah]: a group can be longer than the screen.
  void reveal(int ayah) {
    RenderParagraph? find(RenderObject? o) {
      if (o is RenderParagraph?) return o;
      RenderParagraph? found;
      o.visitChildren((c) => found ??= find(c));
      return found;
    }

    final i = widget.verses.indexWhere((v) => v.ayah == ayah);
    final text = find(_arabic.currentContext?.findRenderObject());
    if (i <= 0 || text == null) {
      Scrollable.ensureVisible(context);
      return;
    }
    final at = widget.verses.take(i).fold<int>(0, (n, v) => n + _arabicOf(v).length + 1);
    final box = text.getBoxesForSelection(TextSelection(baseOffset: at, extentOffset: at + 1)).firstOrNull?.toRect();
    final to = RenderAbstractViewport.of(text).getOffsetToReveal(text, 0, rect: box).offset;
    final p = Scrollable.of(context).position;
    p.jumpTo(to.clamp(p.minScrollExtent, p.maxScrollExtent));
  }

  @override
  Widget build(BuildContext context) {
    final w = widget;
    final pal = Palette.of(context);
    final info = w.translations[w.by];
    final paper = Color.alphaBlend(pal.accent.withValues(alpha: 0.12), pal.paper);
    final passages = [for (final v in w.verses) ?w.passages[v]?[w.by]];
    final others = [
      for (final id in w.ids)
        if (id != w.by) id,
    ];
    final name = others.isEmpty ? null : translatorName(context, info?.translator ?? w.by);

    // What a verse's stretches share: its tap, its band when marked, its colour when it is the other ruku's.
    (TapGestureRecognizer?, TextStyle Function(Color)) look(ContextAyah v) {
      return (
        _single ? null : _tapOf(v.ayah),
        (c) => TextStyle(
          color: w.isOutside(v) ? c.withValues(alpha: _faint) : c,
          backgroundColor: !_single && w.isMarked(v) ? paper : null,
        ),
      );
    }

    final arabic = <InlineSpan>[];
    for (final v in w.verses) {
      final (tap, style) = look(v);
      if (arabic.isNotEmpty) arabic.add(const TextSpan(text: ' '));
      arabic
        ..add(TextSpan(text: v.words.join(' '), style: style(pal.ink), recognizer: tap))
        ..add(TextSpan(text: ' ${v.end}', style: style(pal.accent), recognizer: tap));
    }

    final block = Padding(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (_outsideNote() case final note?)
            Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: Text(
                note,
                key: ValueKey('cx_outside_${w.verses.first.key}'),
                textDirection: TextDirection.ltr,
                style: Theme.of(context).textTheme.labelSmall?.copyWith(color: pal.ink.withValues(alpha: 0.65)),
              ),
            ),
          Text.rich(
            TextSpan(children: arabic),
            key: _arabic,
            textDirection: TextDirection.rtl,
            style: arabicStyle(w.verses.first.edition, Settings.of(context), pal),
          ),
          const SizedBox(height: 6),
          if (passages.isNotEmpty)
            if (_single)
              PassageHeader(
                passage: passages.single,
                label: name,
                others: [
                  for (final p in w.passages[w.verses.single]!.values)
                    if (p != passages.single) p,
                ],
              )
            else
              GroupHeader(passages, label: name),
          _translation(context, look),
          ?_comments(w.by),
          if (others.isNotEmpty)
            for (final v in w.verses) _others(context, v, others),
          for (final id in others) ?_comments(id),
        ],
      ),
    );
    if (!_single) return KeyedSubtree(key: ValueKey('cx_group_${w.verses.first.key}'), child: block);
    final v = w.verses.single;
    return Material(
      color: w.isMarked(v) ? pal.accent.withValues(alpha: 0.12) : Colors.transparent,
      borderRadius: BorderRadius.circular(8),
      child: InkWell(
        key: ValueKey('cx_ayah_${v.key}'),
        borderRadius: BorderRadius.circular(8),
        onTap: () => w.onTap(v),
        child: block,
      ),
    );
  }

  /// "Verses 58–59 belong to the previous ruku"; null when all are of this one.
  String? _outsideNote() {
    final own = widget.verses.indexWhere((v) => !widget.isOutside(v));
    final before = widget.verses.take(own < 0 ? 0 : own).toList();
    final after = widget.verses.skip(before.length).where(widget.isOutside).toList();
    String say(List<ContextAyah> vs, String which) => vs.length == 1
        ? 'Verse ${vs.single.ayah} belongs to the $which ${widget.unitName}'
        : 'Verses ${vs.first.ayah}\u2013${vs.last.ayah} belong to the $which ${widget.unitName}';
    final said = [if (before.isNotEmpty) say(before, 'previous'), if (after.isNotEmpty) say(after, 'next')];
    return said.isEmpty ? null : said.join(' \u00B7 ');
  }

  /// The links to the comments on the group in translation [id]'s commentary; null when it has none.
  Widget? _comments(String id) {
    final w = widget;
    final source = w.commentary;
    if (source == null || !source.editions.containsKey(id)) return null;
    final several = w.ids.where(source.editions.containsKey).length > 1;
    return CommentLinks(
      verses: w.verses,
      comments: w.comments == null ? null : w.comments![id] ?? const [],
      language: !several
          ? ''
          : w.translations[id]?.language == 'ur'
          ? 'Urdu'
          : 'English',
      onOpen: (p) => source.open(context, p),
    );
  }

  /// The group's translation as one paragraph, a small raised number before each verse, as printed.
  Widget _translation(
    BuildContext context,
    (TapGestureRecognizer?, TextStyle Function(Color)) Function(ContextAyah) look,
  ) {
    final w = widget;
    final pal = Palette.of(context);
    final info = w.translations[w.by];
    final urdu = info?.language == 'ur', rtl = info?.rtl ?? false;
    final scale = Settings.of(context).englishScale;
    final style = urdu
        ? urduStyle(scale: scale, color: pal.ink)
        : TextStyle(fontSize: 16 * scale, height: 1.5, color: pal.ink);
    final key = ValueKey('cx_tr_${w.by}_${w.verses.first.key}');
    final texts = [
      for (final v in w.verses)
        if (v.translations[w.by] case final text?) (v, text),
    ];
    // A note's marker is a button of its own: such a text is set verse by verse.
    if (texts.any((t) => noteMarker.hasMatch(t.$2))) {
      return Column(
        key: key,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (v, text) in texts)
            TranslationText(
              text,
              db: w.db,
              editionId: w.by,
              surah: v.surah,
              ayah: v.ayah,
              prefix: '${v.ayah}. ',
              rtl: rtl,
              style: w.isOutside(v) ? style.copyWith(color: pal.ink.withValues(alpha: _faint)) : style,
            ),
        ],
      );
    }
    final spans = <InlineSpan>[];
    for (final (v, text) in texts) {
      final (tap, of) = look(v);
      if (spans.isNotEmpty) spans.add(const TextSpan(text: ' '));
      spans
        ..add(_number(v, style.fontSize!, of(pal.accent)))
        // Keeps the number on the line of its verse's first word.
        ..add(const TextSpan(text: '\u2060'));
      final t = TaggedText.parse(text).shown;
      spans.addAll(t.looks(0, t.plain.length, style: of(pal.ink), onTap: tap));
    }
    return Text.rich(
      TextSpan(children: spans),
      key: key,
      textDirection: rtl ? TextDirection.rtl : TextDirection.ltr,
      style: style,
    );
  }

  /// The number before verse [v], small and raised as printed. In a box, as a note's marker is: no font of the app has
  /// raised digits.
  InlineSpan _number(ContextAyah v, double size, TextStyle look) => WidgetSpan(
    alignment: PlaceholderAlignment.middle,
    child: GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: () => widget.onTap(v),
      child: Container(
        height: size * 1.4,
        color: look.backgroundColor,
        padding: EdgeInsets.symmetric(horizontal: size * 0.05),
        child: Align(
          alignment: Alignment.topCenter,
          widthFactor: 1,
          child: Text(
            '${v.ayah}',
            textDirection: TextDirection.ltr,
            style: TextStyle(fontSize: size * 0.7, height: 1.2, fontWeight: FontWeight.w600, color: look.color),
          ),
        ),
      ),
    ),
  );

  /// The other translations of verse [v], under its number when the group has several.
  Widget _others(BuildContext context, ContextAyah v, List<String> ids) {
    final w = widget;
    final column = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (!_single)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Text(
              'Verse ${v.ayah}',
              key: ValueKey('cx_others_${v.key}'),
              textDirection: TextDirection.ltr,
              style: Theme.of(context).textTheme.labelMedium,
            ),
          ),
        ...translationTexts(
          context,
          w.db,
          v,
          [
            for (final id in ids)
              if (v.translations[id] case final text?) (id, text),
          ],
          w.translations,
          number: _single ? v.ayah : null,
          passages: w.passages[v],
          named: true,
          keyOf: (id) => 'cx_tr_${id}_${v.key}',
        ),
      ],
    );
    if (_single) return column;
    final tile = InkWell(onTap: () => w.onTap(v), child: column);
    return w.isOutside(v) ? Opacity(opacity: _faint, child: tile) : tile;
  }
}

/// The header line of a group's translation: its label, its pages and verses in the print, how many of the verses are
/// verified, and a menu that verifies them all or corrects the group. One verse is edited on its own page.
class GroupHeader extends StatelessWidget {
  const GroupHeader(this.verses, {super.key, this.label});

  /// The group's verses, all of one translation.
  final List<Passage> verses;
  final Widget? label;

  @override
  Widget build(BuildContext context) {
    final edits = Edits.current;
    final first = verses.first, last = verses.last;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) {
        final theme = Theme.of(context).textTheme;
        final accent = Palette.of(context).accent;
        final states = [for (final v in verses) edits.stateAt(v.kind, v.editionId, v.place)];
        final done = states.where((s) => s.verified != null).length;
        final from = PageSpan.parse(edits.pageAt(first.editionId, first.place, first.page));
        final to = PageSpan.parse(edits.pageAt(last.editionId, last.place, last.page));
        return Row(
          textDirection: TextDirection.ltr,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Wrap(
                textDirection: TextDirection.ltr,
                crossAxisAlignment: WrapCrossAlignment.center,
                spacing: 8,
                children: [
                  ?label,
                  if (from != null)
                    Text(
                      PageSpan.label(PageSpan.between(from.start, (to ?? from).end)!),
                      textDirection: TextDirection.ltr,
                      style: theme.labelMedium,
                    ),
                  Text(
                    'verses ${first.ayah}\u2013${last.ayah}',
                    textDirection: TextDirection.ltr,
                    style: theme.labelMedium,
                  ),
                  if (done > 0)
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      textDirection: TextDirection.ltr,
                      children: [
                        Icon(Icons.verified_outlined, size: 14, color: accent),
                        const SizedBox(width: 3),
                        Text(
                          done == verses.length ? 'Verified' : '$done of ${verses.length} verified',
                          textDirection: TextDirection.ltr,
                          style: theme.labelSmall?.copyWith(color: accent),
                        ),
                      ],
                    ),
                  if (states.any((s) => s.edited))
                    Text(
                      'Edited',
                      textDirection: TextDirection.ltr,
                      style: theme.labelSmall?.copyWith(color: Palette.of(context).ink.withAlpha(150)),
                    ),
                ],
              ),
            ),
            if (edits.canEdit)
              SizedBox.fromSize(
                size: MenuDots.size,
                child: PopupMenuButton<String>(
                  key: ValueKey('group_menu_${first.editionId}_${first.place}'),
                  padding: EdgeInsets.zero,
                  tooltip: 'Verify or correct the group',
                  child: const MenuDots(),
                  onSelected: (choice) => _choose(context, choice),
                  itemBuilder: (context) => [
                    if (done < verses.length)
                      PopupMenuItem(value: 'verify', child: menuItem('Verified against the print')),
                    PopupMenuItem(value: 'group', child: menuItem('Correct the group of verses')),
                  ],
                ),
              ),
          ],
        );
      },
    );
  }

  Future<void> _choose(BuildContext context, String choice) async {
    final edits = Edits.current, first = verses.first;
    if (choice == 'verify') {
      await verifyPassages(context, [
        for (final v in verses)
          if (edits.stateAt(v.kind, v.editionId, v.place).verified == null) v,
      ], undo: true);
      return;
    }
    await correctGroup(context, first);
  }
}
