import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../app.dart';
import '../content.dart';
import '../edits/label.dart';
import '../edits/overlay.dart';
import '../mushaf_choice/edition.dart';
import '../notes/note_text.dart';
import '../page_bar.dart';
import '../perf.dart';
import '../pinch.dart';
import '../settings.dart';
import '../surah_art.dart';
import '../surah_intro.dart';
import '../urdu.dart';
import '../verse.dart';
import 'divisions.dart';
import 'unit_band.dart';
import 'verify_unit.dart';

/// Builds what a study plan adds at the end of the Contextual view's top bar,
/// for the unit on screen, as [MushafScreen]'s bar does for the page.
typedef ContextualBar = Widget Function(BuildContext context, DivisionUnit unit);

/// Opens the verse view at an ayah of [division]; completes with the last
/// ayah the reader saw there (as an index), or null.
typedef OpenVerse = Future<int?> Function(BuildContext context, int surah, int ayah, Division division);

/// Opens the Contextual reading view at the unit [unitKey] ('ruku:12'),
/// optionally with [ayah] ('2:255') marked and a [bar] in the top bar.
/// Study plans whose study unit is a ruku use this. An unknown key opens
/// the first division at its first unit.
///
/// [translations] overrides the app's Settings for this view only (a study
/// plan keeps its own): translation ids ('en.sahih', see
/// [ContextSource.translations]) in the order shown, or `const []` for the
/// Arabic alone. Null: the app's Settings. Settings are never written.
Future<void> openContextual(
  BuildContext context,
  Content content,
  String unitKey, {
  String? ayah,
  List<String>? translations,
  ContextualBar? bar,
  MushafEdition? edition,
}) async {
  final source = ContextSource.of(content);
  final divisions = await source.divisions();
  if (!context.mounted || divisions.isEmpty) return;
  final (division, unit) = unitOf(divisions, unitKey);
  final marked = ayah == null ? null : _indexOfKey(source.index, ayah);
  await Navigator.of(context).push(
    SlideFromRight(
      (_) => contextualScreen(
        content,
        division,
        unit,
        ayah: marked,
        translations: translations,
        edition: edition,
        bar: bar,
      ),
    ),
  );
}

/// The unit [key] names, or the first one of its division (or of the first division).
(Division, DivisionUnit) unitOf(List<Division> divisions, String key) {
  final parsed = parseUnitKey(key);
  final division = divisions.firstWhere((d) => d.id == parsed?.$1, orElse: () => divisions.first);
  return (division, division.unit(parsed?.$2 ?? 1) ?? division.units.first);
}

/// The Contextual view of [unit], wired to the app's verse and surah pages. [onUnit]: told of each unit shown.
ContextualScreen contextualScreen(
  Content content,
  Division division,
  DivisionUnit unit, {
  Key? key,
  int? ayah,
  int? shown,
  List<String>? translations,
  ContextualBar? bar,
  MushafEdition? edition,
  void Function(DivisionUnit unit)? onUnit,
}) => ContextualScreen(
  key: key,
  source: ContextSource.of(content),
  division: division,
  unit: unit.seq,
  ayah: ayah,
  shown: shown,
  translations: translations,
  edition: edition,
  bar: bar,
  openVerse: verseOpener(content, edition),
  openSurah: (context, s) => openSurahIntro(context, content, s, edition: edition),
  onUnit: (u) {
    saveLastUnit(content, u);
    onUnit?.call(u);
  },
);

int? _indexOfKey(AyahIndex index, String key) {
  final parts = key.split(':');
  if (parts.length != 2) return null;
  final s = int.tryParse(parts[0]), a = int.tryParse(parts[1]);
  return s == null || a == null ? null : index.of(s, a);
}

/// The last unit read, for "Continue reading" (kept beside the mushaf's last page).
void saveLastUnit(Content content, DivisionUnit u) {
  content.prefs.setString('last_unit', u.key);
  content.prefs.setString('last_unit_label', unitTitle(u, content.surahs));
}

String? lastUnitKey(Content content) => content.prefs.getString('last_unit');
String? lastUnitLabel(Content content) => content.prefs.getString('last_unit_label');

/// The verse view as the Contextual view opens it: it swipes on through
/// the whole Quran, with a band that shows where the ayah sits in its unit
/// and when the next unit starts.
/// [edition]: the script the verse is shown in (default: the reader's mushaf).
OpenVerse verseOpener(Content content, [MushafEdition? edition]) => (context, surah, ayah, division) async {
  final index = AyahIndex(content.surahs);
  final opened = division.unitAt(index.of(surah, ayah));
  var last = index.of(surah, ayah);
  await Navigator.of(context).push(
    SlideFromRight(
      (_) => VerseScreen(
        content: content,
        surah: surah,
        ayah: ayah,
        edition: edition,
        band: (context, s, a) => UnitBand(division: division, index: index, ayah: index.of(s, a), opened: opened),
        onAyah: (s, a) => last = index.of(s, a),
      ),
    ),
  );
  return last;
};

/// "Ruku 12 · al-Baqarah 75–82", or across surahs "… al-Baqarah 280 – Al 'Imran 3".
String unitTitle(DivisionUnit u, List<Surah> surahs) {
  final index = AyahIndex(surahs);
  final (s1, a1) = index.at(u.first);
  final (s2, a2) = index.at(u.last);
  final name = surahs[s1 - 1].nameLatin;
  final range = s1 == s2 ? '$name $a1–$a2' : '$name $a1 – ${surahs[s2 - 1].nameLatin} $a2';
  return '${u.label} · ${a1 == a2 && s1 == s2 ? '$name $a1' : range}';
}

/// "Ruku 126/556 in Quran · 3/10 in surah": the unit's place in the Quran and in its surah. A unit that runs
/// into another surah has only the first.
String unitPlace(DivisionUnit u, AyahIndex index) {
  final units = u.division.units;
  final surah = index.at(u.first).$1;
  final quran = '${u.division.unitName} ${u.seq}/${units.length} in Quran';
  if (index.at(u.last).$1 != surah) return quran;
  final inSurah = [
    for (final o in units)
      if (index.at(o.first).$1 == surah || index.at(o.last).$1 == surah) o.seq,
  ];
  return '$quran  ·  ${inSurah.indexOf(u.seq) + 1}/${inSurah.length} in surah';
}

/// "Juz 7", or "Juz 7–8" for a unit that runs into the next; null without a juz. [starts]: the first ayah of
/// each juz (ContextSource.juzStarts).
String? unitJuz(DivisionUnit u, List<int> starts) {
  final from = starts.where((s) => s <= u.first).length, to = starts.where((s) => s <= u.last).length;
  return from == 0 ? null : 'Juz ${from == to ? from : '$from–$to'}';
}

/// The Contextual reading view: one unit of a division (a ruku) at a time,
/// each ayah with the translations chosen in Settings. Swipe, or the
/// buttons at the end, for the next or previous unit (the next comes from
/// the left, as mushaf pages do). Tap an ayah for the verse view. Each
/// translation has the menu it has there (edit, match words, verified), and
/// the unit's end verifies all of it in one go (verify_unit.dart).
class ContextualScreen extends StatefulWidget {
  const ContextualScreen({
    super.key,
    required this.source,
    required this.division,
    required this.unit,
    required this.openVerse,
    this.ayah,
    this.shown,
    this.bar,
    this.onUnit,
    this.translations,
    this.edition,
    this.openSurah,
  });
  final ContextSource source;
  final Division division;
  final int unit; // seq, 1..n
  final int? ayah; // index of an ayah to mark
  final int? shown; // index of an ayah to bring into view, without a mark
  final ContextualBar? bar;
  final OpenVerse openVerse;
  final void Function(DivisionUnit unit)? onUnit;

  /// Opens a surah's page (surah_intro.dart): a tap on the title (the unit's first surah) or on the
  /// name over a surah's first ayah. Null: neither is a button.
  final void Function(BuildContext context, int surah)? openSurah;

  /// Translation ids to show instead of the app's Settings ([] = Arabic only).
  final List<String>? translations;

  /// The mushaf whose script to show, for this view only (a study plan keeps its own). Null: the
  /// mushaf chosen in Settings. Settings are never written.
  final MushafEdition? edition;

  @override
  State<ContextualScreen> createState() => _ContextualScreenState();
}

class _ContextualScreenState extends State<ContextualScreen> {
  late final PageController _controller = PageController(initialPage: widget.unit - 1);
  late final ValueNotifier<DivisionUnit> _unit = ValueNotifier(widget.division.units[widget.unit - 1]);
  late int? _marked = widget.ayah; // the ayah in colour: the one asked for, or the one just tapped
  late int? _shown = widget.ayah ?? widget.shown; // the ayah to bring into view
  Map<String, TranslationInfo> _translations = {};
  MushafEdition? _juzOf; // the mushaf that _juzStarts are of
  List<int> _juzStarts = const [];

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final edition = widget.edition ?? Settings.of(context).mushaf;
    if (edition == _juzOf) return;
    _juzOf = edition;
    widget.source.juzStarts(edition).then((starts) {
      if (mounted && _juzOf == edition) setState(() => _juzStarts = starts);
    });
  }

  @override
  void initState() {
    super.initState();
    widget.onUnit?.call(_unit.value);
    widget.source.translations().then((ts) {
      if (mounted) setState(() => _translations = {for (final t in ts) t.id: t});
    });
  }

  @override
  void dispose() {
    _controller.dispose();
    _unit.dispose();
    super.dispose();
  }

  void _go(int seq) =>
      _controller.animateToPage(seq - 1, duration: const Duration(milliseconds: 280), curve: Curves.easeOutCubic);

  Future<void> _openVerse(ContextAyah a) async {
    setState(() => _marked = _shown = widget.source.index.of(a.surah, a.ayah));
    final last = await widget.openVerse(context, a.surah, a.ayah, widget.division);
    if (!mounted) return;
    // Back at the ayah the reader got to, in its own unit, without its colour.
    setState(() {
      _marked = null;
      _shown = last ?? _shown;
    });
    if (last == null) return;
    final seq = widget.division.unitAt(last).seq;
    if (seq != _unit.value.seq) _controller.jumpToPage(seq - 1);
  }

  /// The first touch takes the colour of the ayah opened from search (see MushafScreen; a study plan's keeps it).
  void _touched(PointerDownEvent _) {
    if (widget.bar == null && _marked != null) setState(() => _marked = null);
  }

  @override
  Widget build(BuildContext context) => Listener(onPointerDown: _touched, child: _screen(context));

  Widget _screen(BuildContext context) {
    final units = widget.division.units;
    return PinchTextSize(
      child: Scaffold(
        appBar: PageBar(
          title: ValueListenableBuilder<DivisionUnit>(
            valueListenable: _unit,
            builder: (context, u, _) {
              final title = Text(
                unitTitle(u, widget.source.surahs),
                key: const ValueKey('cx_title'),
                textDirection: TextDirection.ltr,
                overflow: TextOverflow.ellipsis,
              );
              final open = widget.openSurah;
              if (open == null) return title;
              final surah = widget.source.index.at(u.first).$1;
              return InkWell(
                key: ValueKey('cx_title_surah_$surah'),
                onTap: () => open(context, surah),
                child: Semantics(button: true, child: title),
              );
            },
          ),
          side: ValueListenableBuilder<DivisionUnit>(
            valueListenable: _unit,
            builder: (context, u, _) {
              final juz = unitJuz(u, _juzStarts);
              if (juz == null) return const SizedBox.shrink();
              return Text(juz, key: const ValueKey('cx_juz'), textDirection: TextDirection.ltr);
            },
          ),
          end: widget.bar == null
              ? null
              : ValueListenableBuilder<DivisionUnit>(
                  valueListenable: _unit,
                  builder: (context, u, _) => widget.bar!(context, u),
                ),
        ),
        body: PageView.builder(
          key: const ValueKey('cx_units'),
          controller: _controller,
          itemCount: units.length,
          onPageChanged: (i) {
            _unit.value = units[i];
            widget.onUnit?.call(units[i]);
          },
          // The page's margin, and the space beside the text of an ayah.
          itemBuilder: (context, i) => EdgeTaps(
            key: ValueKey('cx_unit_${units[i].key}'),
            margin: 22,
            child: _UnitPage(
              source: widget.source,
              unit: units[i],
              marked: _marked,
              shown: _shown,
              translations: _translations,
              ids: widget.translations,
              edition: widget.edition ?? Settings.of(context).mushaf,
              onTap: _openVerse,
              onGo: _go,
              onSurah: widget.openSurah == null ? null : (s) => widget.openSurah!(context, s),
            ),
          ),
        ),
      ),
    );
  }
}

/// One unit: its heading, then each ayah with its translations, then the
/// buttons to the previous and next unit.
class _UnitPage extends StatefulWidget {
  const _UnitPage({
    required this.source,
    required this.unit,
    required this.marked,
    required this.shown,
    required this.translations,
    required this.ids,
    required this.edition,
    required this.onTap,
    required this.onGo,
    this.onSurah,
  });
  final ContextSource source;
  final DivisionUnit unit;
  final int? marked, shown;
  final Map<String, TranslationInfo> translations;
  final List<String>? ids; // the caller's translations, else Settings'
  final MushafEdition edition;
  final void Function(ContextAyah) onTap;
  final void Function(int seq) onGo;
  final void Function(int surah)? onSurah; // a tap on the name over a surah's first ayah

  @override
  State<_UnitPage> createState() => _UnitPageState();
}

class _UnitPageState extends State<_UnitPage> {
  List<ContextAyah>? _ayahs;
  ContextAyah? _basmala; // loaded when a surah begins in this unit
  List<String>? _loadedFor;
  MushafEdition? _loadedEdition;
  final Map<int, GlobalKey> _keys = {};
  int? _scrolledTo;
  final Edits _edits = Edits.current;

  @override
  void initState() {
    super.initState();
    _edits.addListener(_reload);
  }

  @override
  void dispose() {
    _edits.removeListener(_reload);
    super.dispose();
  }

  /// Loads the unit again when the reader saves an edit, here or on a screen opened from here.
  void _reload() {
    if (_loadedFor case final ids?) _load(ids);
  }

  Future<void> _load(List<String> ids) async {
    _loadedFor = ids;
    _loadedEdition = widget.edition;
    final sw = Stopwatch()..start();
    final ayahs = await widget.source.ayahs(widget.unit, ids, widget.edition);
    final basmala = ayahs.any((a) => a.ayah == 1 && basmalaBefore(a.surah))
        ? await widget.source.basmala(ids, widget.edition)
        : null;
    Perf.log('ruku_query_${widget.edition.name}', sw.elapsedMilliseconds);
    if (mounted && identical(_loadedFor, ids)) {
      setState(() {
        _ayahs = ayahs;
        _basmala = basmala;
      });
      Perf.afterFrame('ruku_shown_${widget.edition.name}', sw);
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final ids = widget.ids ?? Settings.of(context).contextTranslations;
    if (_loadedFor == null || _loadedFor!.join(',') != ids.join(',') || _loadedEdition != widget.edition) _load(ids);
  }

  @override
  void didUpdateWidget(_UnitPage old) {
    super.didUpdateWidget(old);
    if (old.edition != widget.edition) _load(_loadedFor ?? const []);
  }

  /// Brings the ayah asked for, or read last, into view once it is laid out.
  void _scrollToShown() {
    final m = widget.shown;
    if (m == null || m == _scrolledTo || m < widget.unit.first || m > widget.unit.last) return;
    _scrolledTo = m;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final c = _keys[m]?.currentContext;
      if (c != null && c.mounted) Scrollable.ensureVisible(c);
    });
  }

  @override
  Widget build(BuildContext context) {
    final ayahs = _ayahs;
    if (ayahs == null) return const SizedBox.expand();
    _scrollToShown();
    final pal = Palette.of(context);
    final settings = Settings.of(context);
    final ids = widget.ids ?? settings.contextTranslations;
    final u = widget.unit;
    final surahs = widget.source.surahs;
    final index = widget.source.index;
    final units = u.division.units;
    final theme = Theme.of(context).textTheme;
    final verses = {for (final a in ayahs) a: _passages(a, ids, widget.translations)};
    return SingleChildScrollView(
      key: const ValueKey('cx_scroll'),
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Directionality(
            textDirection: TextDirection.ltr,
            child: Text(
              '${unitPlace(u, index)}${u.title == null ? '' : '  ·  ${u.title}'}',
              key: const ValueKey('cx_place'),
              style: theme.labelMedium?.copyWith(color: pal.accent),
            ),
          ),
          for (final a in ayahs) ...[
            if (a != ayahs.first && a.ayah != 1) Divider(height: 1, color: pal.ink.withValues(alpha: 0.08)),
            if (a.ayah == 1)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Center(
                  child: widget.onSurah == null
                      ? SurahName(a.surah, surahs[a.surah - 1].nameAr, size: 40)
                      : InkWell(
                          key: ValueKey('cx_surah_${a.surah}'),
                          onTap: () => widget.onSurah!(a.surah),
                          child: Semantics(
                            button: true,
                            child: SurahName(a.surah, surahs[a.surah - 1].nameAr, size: 40),
                          ),
                        ),
                ),
              ),
            if (a.ayah == 1 && basmalaBefore(a.surah) && _basmala != null)
              _Basmala(
                key: ValueKey('cx_basmala_${a.surah}'),
                basmala: _basmala!,
                ids: ids,
                translations: widget.translations,
                db: widget.source.db,
              ),
            _AyahTile(
              key: _keys.putIfAbsent(index.of(a.surah, a.ayah), GlobalKey.new),
              ayah: a,
              ids: ids,
              translations: widget.translations,
              passages: verses[a]!,
              db: widget.source.db,
              marked: widget.marked == index.of(a.surah, a.ayah),
              onTap: () => widget.onTap(a),
            ),
          ],
          VerifyUnit(
            name: u.division.unitName.toLowerCase(),
            title: unitTitle(u, surahs),
            translations: [
              for (final id in ids)
                if ([for (final a in ayahs) ?verses[a]![id]] case final all when all.isNotEmpty)
                  (widget.translations[id]?.translator ?? id, all),
            ],
          ),
          const SizedBox(height: 16),
          // In RTL the next unit is on the left, where swiping brings it from.
          Row(
            children: [
              if (u.seq > 1)
                OutlinedButton.icon(
                  key: const ValueKey('cx_prev'),
                  onPressed: () => widget.onGo(u.seq - 1),
                  icon: const Icon(Icons.east),
                  label: Text('${u.division.unitName} ${u.seq - 1}', textDirection: TextDirection.ltr),
                ),
              const Spacer(),
              if (u.seq < units.length)
                FilledButton.tonalIcon(
                  key: const ValueKey('cx_next'),
                  onPressed: () => widget.onGo(u.seq + 1),
                  icon: const Icon(Icons.west),
                  label: Text('Next: ${u.division.unitName} ${u.seq + 1}', textDirection: TextDirection.ltr),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

/// The translations [ids] of [ayah] as passages, for their menus: by translation id.
Map<String, Passage> _passages(ContextAyah ayah, List<String> ids, Map<String, TranslationInfo> translations) => {
  for (final id in ids)
    if (ayah.translations[id] case final text?)
      id: Passage(
        kind: translationKind,
        editionId: id,
        surah: ayah.surah,
        ayah: ayah.ayah,
        text: text,
        page: ayah.pages[id]?.toString(),
        groups: ayah.groups[id],
        title: '${ayah.key} · ${translations[id]?.translator ?? id}',
        rtl: translations[id]?.rtl ?? false,
        urdu: translations[id]?.language == 'ur',
        arabic: [for (final (i, w) in ayah.words.indexed) (i + 1, w)],
        arabicFont: ayah.edition == MushafEdition.indopak ? 'IndoPak' : 'Hafs',
      ),
};

/// One ayah: the Arabic with its end mark, then each chosen translation.
class _AyahTile extends StatelessWidget {
  const _AyahTile({
    super.key,
    required this.ayah,
    required this.ids,
    required this.translations,
    required this.passages,
    required this.db,
    required this.marked,
    required this.onTap,
  });
  final ContextAyah ayah;
  final List<String> ids;
  final Map<String, TranslationInfo> translations;
  final Map<String, Passage> passages;
  final DatabaseExecutor db;
  final bool marked;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final s = Settings.of(context);
    final shown = [
      for (final id in ids)
        if (ayah.translations[id] case final text?) (id, text),
    ];
    return Material(
      color: marked ? pal.accent.withValues(alpha: 0.12) : Colors.transparent,
      borderRadius: BorderRadius.circular(8),
      child: InkWell(
        key: ValueKey('cx_ayah_${ayah.key}'),
        borderRadius: BorderRadius.circular(8),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 10),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text.rich(
                TextSpan(
                  children: [
                    TextSpan(text: ayah.words.join(' ')),
                    TextSpan(
                      text: ' ${ayah.end}',
                      style: TextStyle(color: pal.accent),
                    ),
                  ],
                ),
                textDirection: TextDirection.rtl,
                key: ValueKey('cx_arabic_${ayah.key}'),
                style: _arabicStyle(ayah.edition, s, pal),
              ),
              ..._translationTexts(
                context,
                db,
                ayah,
                shown,
                translations,
                number: ayah.ayah,
                passages: passages,
                keyOf: (id) => 'cx_tr_${id}_${ayah.key}',
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The Arabic of the Contextual view in [edition]'s script and font.
TextStyle _arabicStyle(MushafEdition edition, Settings s, Palette pal) => edition == MushafEdition.indopak
    // No letter spacing: it turns off the IndoPak font's circles around ayah numbers.
    ? TextStyle(
        fontFamily: 'IndoPak',
        fontSize: s.arabicSize * indoPakScale,
        height: indoPakLineHeight,
        color: pal.ink,
        letterSpacing: 0,
      )
    : TextStyle(fontFamily: 'Hafs', fontSize: s.arabicSize, height: 1.8, color: pal.ink);

/// The translations [shown] (id, text) under [ayah], each with its
/// translator's name when there are several, and with the menu of its passage
/// when given; English ones start with [number] when given.
List<Widget> _translationTexts(
  BuildContext context,
  DatabaseExecutor db,
  ContextAyah ayah,
  List<(String, String)> shown,
  Map<String, TranslationInfo> translations, {
  int? number,
  Map<String, Passage>? passages,
  required String Function(String id) keyOf,
  TextAlign? align,
}) {
  final pal = Palette.of(context);
  final s = Settings.of(context);
  Widget name(String id) => Text(
    translations[id]?.translator ?? id,
    textDirection: TextDirection.ltr,
    textAlign: align,
    style: Theme.of(context).textTheme.labelSmall?.copyWith(color: pal.accent),
  );
  return [
    for (final (id, text) in shown) ...[
      const SizedBox(height: 6),
      if (passages?[id] case final passage?)
        PassageHeader(
          passage: passage,
          others: [
            for (final p in passages!.values)
              if (p != passage) p,
          ],
          label: shown.length > 1 ? name(id) : null,
        )
      else if (shown.length > 1)
        name(id),
      if (translations[id]?.language == 'ur')
        UrduText(text, key: ValueKey(keyOf(id)))
      else
        TranslationText(
          text,
          key: ValueKey(keyOf(id)),
          db: db,
          editionId: id,
          surah: ayah.surah,
          ayah: ayah.ayah,
          prefix: (translations[id]?.rtl ?? false) || number == null ? '' : '$number. ',
          rtl: translations[id]?.rtl ?? false,
          align: align,
          style: TextStyle(fontSize: 16 * s.englishScale, height: 1.5, color: pal.ink),
        ),
    ],
  ];
}

/// The basmala before a surah's first ayah (not before al-Fatiha or
/// at-Tawbah): 1:1's words, centred, without its ayah number, and its
/// translations. Not an ayah of the surah, so not tappable.
class _Basmala extends StatelessWidget {
  const _Basmala({super.key, required this.basmala, required this.ids, required this.translations, required this.db});
  final ContextAyah basmala;
  final List<String> ids;
  final Map<String, TranslationInfo> translations;
  final DatabaseExecutor db;

  @override
  Widget build(BuildContext context) {
    final shown = [
      for (final id in ids)
        if (basmala.translations[id] case final text?) (id, text),
    ];
    return Padding(
      padding: const EdgeInsets.fromLTRB(6, 4, 6, 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            basmala.words.join(' '),
            textAlign: TextAlign.center,
            textDirection: TextDirection.rtl,
            style: _arabicStyle(basmala.edition, Settings.of(context), Palette.of(context)),
          ),
          ..._translationTexts(
            context,
            db,
            basmala,
            shown,
            translations,
            keyOf: (id) => 'cx_basmala_tr_$id',
            align: TextAlign.center,
          ),
        ],
      ),
    );
  }
}
