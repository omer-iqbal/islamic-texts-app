/// How far the reader has matched words and verified, in each translation (Settings > Verifying >
/// Progress). It counts the app's own text with the reader's waiting edits over it, as the
/// reading screens show it (code/docs/word-matching.md).
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../app.dart';
import '../content.dart';
import '../edits/overlay.dart';
import '../notes/editions.dart';
import '../settings.dart';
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
  int notesVerified = 0, notesWaiting = 0;

  int get started => places.where((p) => p.matched > 0).length;
  int get complete => places.where((p) => p.complete).length;
  int get verified => places.where((p) => p.verified).length;
  int get waiting => places.where((p) => p.waiting).length + notesWaiting;
  bool get any => places.isNotEmpty || notesVerified > 0 || notesWaiting > 0;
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

  // The passages verified as shown: the app's verifications and the reader's waiting ones.
  bool verifiedNow(String kind, String edition, String place, String part) {
    final at = place.split(':').map(int.tryParse).toList();
    if (at.length != 2 || at.contains(null)) return false;
    return edits.state(kind, edition, at[0]!, at[1]!, part).verified != null;
  }

  final verified = <String>{}, notesVerified = <String, int>{};
  final passages = {
    ...edits.verifiedPassages,
    for (final e in edits.waitingEdits) (e.kind, e.editionId, e.place, e.part),
  };
  for (final (kind, edition, place, part) in passages) {
    if (!verifiedNow(kind, edition, place, part)) continue;
    if (kind == translationKind) verified.add('$edition|$place');
    if (kind == noteKind) notesVerified.update(edition, (n) => n + 1, ifAbsent: () => 1);
  }

  final out = <EditionProgress>[];
  for (final info in infos) {
    final notesId = notesOf[info.id] ?? info.id;
    final p = EditionProgress(info, ayahs: ayahs[info.id] ?? 0, notes: notes[notesId] ?? 0)
      ..notesVerified = notesVerified[notesId] ?? 0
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
    final x = (b.places.length + b.notesVerified) - (a.places.length + a.notesVerified);
    return x != 0 ? x : order[a]! - order[b]!;
  });
  return out;
}

/// [n] [thing]s: 1 ayah, 2 ayahs.
String _count(int n, String thing) => '$n $thing${n == 1 ? '' : 's'}';

/// What one translation's line says: word matching, verification, and what waits on this phone.
String progressSummary(EditionProgress p) {
  if (!p.any) return 'Nothing yet';
  final notes = p.notes > 0 ? ' and ${p.notesVerified} of ${_count(p.notes, 'note')}' : '';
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
    subtitle: const Text('Word matching and verification, by translation'),
    trailing: const Icon(Icons.chevron_right),
    onTap: () => Navigator.of(context).push(SlideFromRight((_) => ProgressScreen(content: content))),
  );
}

/// Each translation's word matching and verification; tap one for its ayahs, an ayah to open it.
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
  late Future<List<EditionProgress>> _progress = loadProgress(widget.content.db, _edits);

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

  void _reload() => setState(() => _progress = loadProgress(widget.content.db, _edits));

  void _open(AyahProgress a) =>
      Navigator.of(context)
          .push(SlideFromRight((_) => VerseScreen(content: widget.content, surah: a.surah, ayah: a.ayah)));

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text('Progress', textDirection: TextDirection.ltr),
        actions: closeAction(context),
      ),
      body: Directionality(
        textDirection: TextDirection.ltr,
        child: FutureBuilder<List<EditionProgress>>(
          future: _progress,
          builder: (context, snap) {
            final list = snap.data;
            if (list == null) return const SizedBox.expand();
            return ListView(
              key: const ValueKey('progress_list'),
              padding: const EdgeInsets.fromLTRB(8, 8, 8, 32),
              children: [
                for (final p in list)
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
              ],
            );
          },
        ),
      ),
    );
  }
}
