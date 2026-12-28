/// How far the reader has matched words and verified, in each translation, commentary and hadith collection (Settings >
/// Verifying > Progress). It counts the app's own text with the reader's waiting edits over it, as the
/// reading screens show it (code/docs/word-matching.md). An ayah is verified together with its notes.
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../app.dart';
import '../content.dart';
import '../edits/overlay.dart';
import '../hadith.dart';
import '../lookup.dart';
import '../notes/editions.dart';
import '../page_bar.dart';
import '../settings.dart';
import '../tafsir.dart';
import '../verse.dart';
import 'word_tags.dart';

/// One ayah of a translation with some progress.
class AyahProgress {
  AyahProgress(this.surah, this.ayah, {this.words = 0});
  final int surah, ayah;

  /// The ayah's Arabic words, and how many of them are matched.
  final int words;
  int matched = 0;
  bool verified = false;

  /// Something of it is on this phone, not yet in the app's text.
  bool waiting = false;

  bool get complete => words > 0 && matched >= words;
}

/// The progress of one translation.
class EditionProgress {
  EditionProgress(this.info, {required this.ayahs, required this.notes});
  final TranslationInfo info;

  /// The ayahs of the translation, and the notes of its notes edition.
  final int ayahs, notes;

  /// The ayahs with some progress, in the Quran's order.
  final List<AyahProgress> places = [];
  int notesWaiting = 0;

  int get started => places.where((p) => p.matched > 0).length;
  int get complete => places.where((p) => p.complete).length;
  int get verified => places.where((p) => p.verified).length;
  int get waiting => places.where((p) => p.waiting).length + notesWaiting;
  bool get any => places.isNotEmpty || notesWaiting > 0;
}

Future<bool> _hasTable(DatabaseExecutor db, String name) async =>
    (await db.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [name])).isNotEmpty;

/// Every translation a reader can choose, with its progress: those with some first.
Future<List<EditionProgress>> loadProgress(DatabaseExecutor db, Edits edits) async {
  final infos = await loadTranslations(db);
  final notesOf = {
    for (final r in await db.rawQuery('SELECT edition_id, coalesce(notes_edition_id, edition_id) n FROM edition'))
      r['edition_id'] as String: r['n'] as String,
  };
  final ayahs = {
    for (final r in await db.rawQuery('SELECT edition_id, count(*) n FROM quran_translation_text GROUP BY edition_id'))
      r['edition_id'] as String: r['n'] as int,
  };
  final notes = {
    for (final r in await db.rawQuery('SELECT edition_id, count(*) n FROM quran_commentary GROUP BY edition_id'))
      r['edition_id'] as String: r['n'] as int,
  };
  final words = {
    for (final r in await db.rawQuery(
      "SELECT surah_no, ayah_no, count(*) n FROM word WHERE kind = 'word' GROUP BY surah_no, ayah_no",
    ))
      '${r['surah_no']}:${r['ayah_no']}': r['n'] as int,
  };

  // The Arabic words matched in each ayah of each translation ('edition|s:a'): the app's text,
  // then the reader's waiting edits over it.
  final matched = <String, Set<int>>{};
  if (await _hasTable(db, 'word_match')) {
    for (final r in await db.rawQuery(
      'SELECT m.edition_id, m.surah_no, m.ayah_no, w.word_position FROM word_match m '
      'JOIN word w ON w.word_id BETWEEN m.first_word_id AND m.last_word_id '
      "WHERE m.kind IN ('match', 'untranslated') AND w.kind = 'word'",
    )) {
      (matched['${r['edition_id']}|${r['surah_no']}:${r['ayah_no']}'] ??= {}).add(r['word_position'] as int);
    }
  }
  final waiting = <String>{}, notesWaiting = <String, int>{};
  for (final e in edits.waitingEdits) {
    if (e.kind == noteKind) {
      notesWaiting.update(e.editionId, (n) => n + 1, ifAbsent: () => 1);
      continue;
    }
    if (e.kind != translationKind) continue;
    final k = '${e.editionId}|${e.place}';
    waiting.add(k);
    final m = TaggedText.parse(e.shown ?? '').matched;
    if (m.isEmpty) {
      matched.remove(k);
    } else {
      matched[k] = m;
    }
  }

  final verified = {for (final (edition, place) in _verifiedNow(edits, translationKind)) '$edition|$place'};

  final out = <EditionProgress>[];
  for (final info in infos) {
    final notesId = notesOf[info.id] ?? info.id;
    final p = EditionProgress(info, ayahs: ayahs[info.id] ?? 0, notes: notes[notesId] ?? 0)
      ..notesWaiting = notesWaiting[notesId] ?? 0;
    final places = <String>{
      for (final k in {...matched.keys, ...verified, ...waiting})
        if (k.startsWith('${info.id}|')) k.substring(info.id.length + 1),
    };
    for (final place in places) {
      final at = place.split(':').map(int.parse).toList();
      final k = '${info.id}|$place';
      p.places.add(
        AyahProgress(at[0], at[1], words: words[place] ?? 0)
          ..matched = matched[k]?.length ?? 0
          ..verified = verified.contains(k)
          ..waiting = waiting.contains(k),
      );
    }
    p.places.sort((a, b) => a.surah != b.surah ? a.surah - b.surah : a.ayah - b.ayah);
    out.add(p);
  }
  // Those with progress first (the most first), the rest in the usual order.
  final order = {for (final (i, p) in out.indexed) p: i};
  out.sort((a, b) {
    final x = b.places.length - a.places.length;
    return x != 0 ? x : order[a]! - order[b]!;
  });
  return out;
}

/// The passages of [kind] verified as shown, as (edition, place): the app's verifications and the
/// reader's waiting ones.
Set<(String, String)> _verifiedNow(Edits edits, String kind) => {
  for (final (k, edition, place, _) in [
    ...edits.verifiedPassages,
    for (final e in edits.waitingEdits) (e.kind, e.editionId, e.place, e.part),
  ])
    if (k == kind && edits.stateAt(kind, edition, place).verified != null) (edition, place),
};

/// The progress of one commentary: how many of its [passages] are verified.
class TafsirProgress {
  TafsirProgress(this.edition, this.passages);
  final TafsirEdition edition;
  final int passages;

  /// The places verified, in the work's order.
  final List<String> verified = [];
  int waiting = 0;
}

/// Every commentary with its progress: those with some first.
Future<List<TafsirProgress>> loadTafsirProgress(Database db, Edits edits) async {
  final counts = {
    for (final r in await db.rawQuery('SELECT edition_id, count(*) n FROM tafsir_passage GROUP BY edition_id'))
      r['edition_id'] as String: r['n'] as int,
  };
  final now = _verifiedNow(edits, tafsirKind);
  final out = <TafsirProgress>[];
  for (final e in await tafsirEditions(db)) {
    final p = TafsirProgress(e, counts[e.id] ?? 0);
    final mine = {
      for (final (edition, place) in now)
        if (edition == e.id) place,
    };
    if (mine.isNotEmpty) {
      for (final r in await db.rawQuery('SELECT place FROM tafsir_passage WHERE edition_id = ? ORDER BY seq', [e.id])) {
        if (mine.contains(r['place'])) p.verified.add(r['place'] as String);
      }
      p.waiting = p.verified.where((place) => edits.waitingAt(tafsirKind, e.id, place) != null).length;
    }
    out.add(p);
  }
  final order = {for (final (i, p) in out.indexed) p: i};
  return out..sort((a, b) {
    final x = b.verified.length - a.verified.length;
    return x != 0 ? x : order[a]! - order[b]!;
  });
}

/// What a commentary's line says.
String tafsirProgressSummary(TafsirProgress p) => _verifiedSummary(p.verified.length, p.passages, 'passage', p.waiting);

String _verifiedSummary(int verified, int all, String thing, int waiting) => verified == 0
    ? 'Nothing yet'
    : [
        'Verified $verified of $all $thing${all == 1 || thing == 'hadith' ? '' : 's'}',
        if (waiting > 0) '$waiting on this phone, not yet in the app\'s text',
      ].join('\n');

/// The progress of one hadith collection: how many of its [count] hadith have a verified Arabic.
class HadithProgress {
  HadithProgress(this.collection, this.count);
  final HadithCollection collection;
  final int count;

  /// The hadith verified, in the print's order: the key, and the number the print gives it.
  final List<(String key, String number)> verified = [];
  int waiting = 0;
}

/// Every hadith collection with its progress, in the order of the home screen.
Future<List<HadithProgress>> loadHadithProgress(
  DatabaseExecutor h,
  Edits edits,
  List<HadithCollection> collections,
) async {
  await edits.openHadith(h);
  final counts = {
    for (final r in await h.rawQuery('SELECT collection, count(*) n FROM hadith GROUP BY collection'))
      r['collection'] as String: r['n'] as int,
  };
  final edition = {for (final (edition, place) in _verifiedNow(edits, hadithTextKind)) place: edition};
  final out = [for (final c in collections) HadithProgress(c, counts[c.id] ?? 0)];
  for (final p in out) {
    if (!edition.keys.any((k) => k.startsWith('${p.collection.id}:'))) continue;
    for (final r in await h.rawQuery('SELECT key FROM hadith WHERE collection = ? ORDER BY seq', [p.collection.id])) {
      final key = r['key'] as String;
      if (!edition.containsKey(key)) continue;
      final refs = await h.rawQuery('SELECT scheme, value FROM hadith_ref WHERE hadith_key = ? ORDER BY rowid', [key]);
      p.verified.add((
        key,
        hadithDisplayNumber(p.collection.id, [for (final x in refs) (x['scheme'] as String, x['value'] as String)]),
      ));
      if (edits.waitingAt(hadithTextKind, edition[key]!, key) != null) p.waiting++;
    }
  }
  return out;
}

/// [n] [thing]s: 1 ayah, 2 ayahs.
String _count(int n, String thing) => '$n $thing${n == 1 ? '' : 's'}';

/// What one translation's line says: word matching, verification, and what waits on this phone.
String progressSummary(EditionProgress p) {
  if (!p.any) return 'Nothing yet';
  final notes = p.notes > 0 ? ', with their notes' : '';
  return [
    'Words matched in ${_count(p.started, 'ayah')}, ${p.complete} complete',
    'Verified ${p.verified} of ${_count(p.ayahs, 'ayah')}$notes',
    if (p.waiting > 0) '${p.waiting} on this phone, not yet in the app\'s text',
  ].join('\n');
}

/// What one ayah's line says.
String ayahSummary(AyahProgress a) => [
  if (a.matched > 0) 'words ${a.matched}/${a.words}',
  if (a.verified) 'verified',
  if (a.waiting) 'on this phone',
].join(' · ');

/// The Settings row that opens the Progress screen.
class ProgressTile extends StatelessWidget {
  const ProgressTile({super.key, required this.content});
  final Content content;

  @override
  Widget build(BuildContext context) => ListTile(
    key: const ValueKey('progress_tile'),
    contentPadding: EdgeInsets.zero,
    title: const Text('Progress'),
    subtitle: const Text('Word matching and verification, by translation, commentary and hadith collection'),
    trailing: const Icon(Icons.chevron_right),
    onTap: () => Navigator.of(context).push(SlideFromRight((_) => ProgressScreen(content: content))),
  );
}

/// Each translation's word matching and verification, then each commentary's verification; tap one for
/// its ayahs or passages, and one of those to open it.
class ProgressScreen extends StatefulWidget {
  const ProgressScreen({super.key, required this.content});
  final Content content;

  @override
  State<ProgressScreen> createState() => _ProgressScreenState();
}

class _ProgressScreenState extends State<ProgressScreen> {
  /// An ayah list longer than this shows its first ones and a count of the rest.
  static const _shown = 300;

  final Edits _edits = Edits.current;
  List<EditionProgress>? _translations;
  List<TafsirProgress> _tafsirs = const [];
  List<HadithProgress> _hadith = const [];
  Database? _tafsirDb;

  /// The translations first: the commentaries' database may still have to be copied out of the APK.
  Future<void> _load() async {
    final translations = await loadProgress(widget.content.db, _edits);
    if (!mounted) return;
    setState(() => _translations = translations);
    final db = await widget.content.tafsir();
    if (db != null) {
      final tafsirs = await loadTafsirProgress(db, _edits);
      if (!mounted) return;
      setState(() {
        _tafsirDb = db;
        _tafsirs = tafsirs;
      });
    }
    final h = await widget.content.hadith();
    if (h == null) return;
    final hadith = await loadHadithProgress(h, _edits, widget.content.collections);
    if (mounted) setState(() => _hadith = hadith);
  }

  @override
  void initState() {
    super.initState();
    _load();
    _edits.addListener(_load);
  }

  @override
  void dispose() {
    _edits.removeListener(_load);
    super.dispose();
  }

  void _open(AyahProgress a) =>
      Navigator.of(context)
          .push(SlideFromRight((_) => VerseScreen(content: widget.content, surah: a.surah, ayah: a.ayah)));

  Future<void> _openPassage(Database db, TafsirEdition e, String place) async {
    final p = await tafsirPassage(db, e.id, place);
    if (p == null || !mounted) return;
    final content = widget.content;
    await Navigator.of(context).push(
      SlideFromRight(
        (_) => TafsirScreen(
          db: db,
          edition: e,
          passage: p,
          onWord: lookupIn(content),
          onAyah: (context, s, a) =>
              Navigator.of(context).push(SlideFromRight((_) => VerseScreen(content: content, surah: s, ayah: a))),
        ),
      ),
    );
  }

  /// 'Al-Baqara 2:1-5', 'Al-Baqara 2:intro', "The author's introduction".
  String _placeName(String place) {
    final surah = int.tryParse(place.split(':').first);
    return surah == null ? "The author's introduction" : '${widget.content.surahs[surah - 1].nameLatin} $place';
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final translations = _translations;
    return Scaffold(
      appBar: PageBar(title: const Text('Progress', textDirection: TextDirection.ltr)),
      body: Directionality(
        textDirection: TextDirection.ltr,
        child: translations == null
            ? const SizedBox.expand()
            : ListView(
                key: const ValueKey('progress_list'),
                padding: const EdgeInsets.fromLTRB(8, 8, 8, 32),
                children: [
                  for (final p in translations)
                    ExpansionTile(
                      key: ValueKey('progress_${p.info.id}'),
                      enabled: p.places.isNotEmpty,
                      title: Text(p.info.translator, style: TextStyle(color: p.any ? pal.accent : null)),
                      subtitle: Text(progressSummary(p)),
                      children: [
                        for (final a in p.places.take(_shown))
                          ListTile(
                            key: ValueKey('progress_${p.info.id}_${a.surah}:${a.ayah}'),
                            dense: true,
                            leading: Icon(
                              a.matched > 0 ? Icons.link : Icons.verified_outlined,
                              size: 18,
                              color: a.complete || a.matched == 0 ? pal.accent : pal.ink.withAlpha(110),
                            ),
                            title: Text('${widget.content.surahs[a.surah - 1].nameLatin} ${a.surah}:${a.ayah}'),
                            subtitle: Text(ayahSummary(a)),
                            onTap: () => _open(a),
                          ),
                        if (p.places.length > _shown)
                          ListTile(dense: true, title: Text('and ${p.places.length - _shown} more')),
                      ],
                    ),
                  if (_tafsirs.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 20, 16, 4),
                      child: Text(
                        'Commentaries',
                        style: Theme.of(context).textTheme.titleSmall?.copyWith(color: pal.accent),
                      ),
                    ),
                  for (final p in _tafsirs)
                    ExpansionTile(
                      key: ValueKey('progress_tafsir_${p.edition.id}'),
                      enabled: p.verified.isNotEmpty,
                      title: Text(
                        '${p.edition.author} \u00B7 ${p.edition.title}',
                        style: TextStyle(color: p.verified.isNotEmpty ? pal.accent : null),
                      ),
                      subtitle: Text(tafsirProgressSummary(p)),
                      children: [
                        for (final place in p.verified.take(_shown))
                          ListTile(
                            key: ValueKey('progress_tafsir_${p.edition.id}_$place'),
                            dense: true,
                            leading: Icon(Icons.verified_outlined, size: 18, color: pal.accent),
                            title: Text(_placeName(place)),
                            onTap: () => _openPassage(_tafsirDb!, p.edition, place),
                          ),
                        if (p.verified.length > _shown)
                          ListTile(dense: true, title: Text('and ${p.verified.length - _shown} more')),
                      ],
                    ),
                  if (_hadith.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 20, 16, 4),
                      child: Text('Hadith', style: Theme.of(context).textTheme.titleSmall?.copyWith(color: pal.accent)),
                    ),
                  for (final p in _hadith)
                    ExpansionTile(
                      key: ValueKey('progress_hadith_${p.collection.id}'),
                      enabled: p.verified.isNotEmpty,
                      title: Text(
                        p.collection.nameEn,
                        style: TextStyle(color: p.verified.isNotEmpty ? pal.accent : null),
                      ),
                      subtitle: Text(_verifiedSummary(p.verified.length, p.count, 'hadith', p.waiting)),
                      children: [
                        for (final (key, number) in p.verified.take(_shown))
                          ListTile(
                            key: ValueKey('progress_hadith_$key'),
                            dense: true,
                            leading: Icon(Icons.verified_outlined, size: 18, color: pal.accent),
                            title: Text('${p.collection.nameEn.replaceFirst('Sahih ', '')} $number'.trim()),
                            onTap: () => openHadith(context, widget.content, p.collection, key),
                          ),
                        if (p.verified.length > _shown)
                          ListTile(dense: true, title: Text('and ${p.verified.length - _shown} more')),
                      ],
                    ),
                ],
              ),
      ),
    );
  }
}
