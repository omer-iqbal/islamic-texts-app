/// The reader's own translations (data/text/own.csv, design: code/docs/reviewed-edits.md,
/// "My translations"): English and Urdu, of an ayah or a hadith, with notes and a state.
/// They are not in the translation chooser: each is shown, under the others, where it has
/// text, with a button to write one where it has none.
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../app.dart';
import '../notes/note_text.dart';
import '../settings.dart';
import '../urdu.dart';
import 'label.dart';
import 'own_editor.dart';
import 'overlay.dart';

class OwnEdition {
  const OwnEdition(this.id, this.language, {this.rtl = false});
  final String id, language;
  final bool rtl;
  bool get urdu => id == 'ur.own';
}

const List<OwnEdition> ownEditions = [OwnEdition('en.own', 'English'), OwnEdition('ur.own', 'Urdu', rtl: true)];

/// The states of an own translation, and their names.
const Map<String, String> ownStatuses = {'draft': 'Draft', 'needs_look': 'Needs another look', 'complete': 'Complete'};

/// Where an own translation is: an ayah ('2:255') or a hadith ('bukhari:1').
class OwnPlace {
  const OwnPlace.quran(int surah, int ayah)
    : textKind = translationKind,
      noteKind = quranNoteKind,
      place = '$surah:$ayah';
  const OwnPlace.hadith(String key) : textKind = hadithTranslationKind, noteKind = hadithNoteKind, place = key;
  final String textKind, noteKind, place;
}

/// One place's own text: the translation (null: none), its notes by number, its state.
class OwnText {
  const OwnText(this.text, this.notes, this.status);
  static const none = OwnText(null, {}, 'draft');
  final String? text;
  final Map<String, String> notes;
  final String status;
  bool get isEmpty => text == null;
}

/// The own text of [editionId] on [surah]:[ayah] in the content database.
Future<OwnText> loadOwnQuran(DatabaseExecutor db, String editionId, int surah, int ayah) async {
  final t = await db.rawQuery(
    'SELECT text FROM quran_translation_text WHERE edition_id = ? AND surah_no = ? AND ayah_no = ?',
    [editionId, surah, ayah],
  );
  if (t.isEmpty) return OwnText.none;
  final notes = await db.rawQuery(
    'SELECT c.note_no, c.text FROM quran_commentary c JOIN word w ON w.word_id = c.first_word_id '
    "WHERE c.edition_id = ? AND w.surah_no = ? AND w.ayah_no = ? ORDER BY c.seq",
    [editionId, surah, ayah],
  );
  return OwnText(t.first['text'] as String, {
    for (final n in notes) n['note_no'] as String: n['text'] as String,
  }, await ownStatus(db, editionId, '$surah:$ayah') ?? 'complete');
}

/// The own text of [editionId] on hadith [key]: the text and notes in the hadith database, the
/// state in the content database. The first call also clears the edits the build has.
Future<OwnText> loadOwnHadith(DatabaseExecutor hadith, DatabaseExecutor content, String editionId, String key) async {
  await Edits.current.clearArrivedHadith(hadith, content);
  final id = '$editionId.${key.split(':').first}';
  final t = await hadith.rawQuery(
    'SELECT text FROM hadith_translation_text WHERE translation_id = ? AND hadith_key = ? ORDER BY seq',
    [id, key],
  );
  if (t.isEmpty) return OwnText.none;
  final hasNotes = (await hadith.rawQuery(
    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hadith_translation_note'",
  )).isNotEmpty;
  final notes = hasNotes
      ? await hadith.rawQuery(
          'SELECT note_no, text FROM hadith_translation_note WHERE translation_id = ? AND hadith_key = ? ORDER BY seq',
          [id, key],
        )
      : const <Map<String, Object?>>[];
  return OwnText(t.first['text'] as String, {
    for (final n in notes) n['note_no'] as String: n['text'] as String,
  }, await ownStatus(content, editionId, key) ?? 'complete');
}

/// [base] (the app's own text) with the reader's waiting edits over it.
OwnText ownShown(OwnPlace at, String editionId, OwnText base) {
  var text = base.text, status = base.status;
  final notes = {...base.notes};
  for (final e in Edits.current.ownWaiting(at.textKind, at.noteKind, editionId, at.place)) {
    final t = e.text ?? '';
    if (e.kind == at.textKind) {
      text = t.isEmpty ? null : t;
      status = e.status;
    } else if (t.isEmpty) {
      notes.remove(e.part);
    } else {
      notes[e.part] = t;
    }
  }
  return text == null ? OwnText.none : OwnText(text, notes, status);
}

/// The own translations of one place, under the others: each with its label, state and menu,
/// then a button to write each that has no text yet.
class OwnSection extends StatefulWidget {
  const OwnSection({super.key, required this.at, required this.title, required this.load, required this.db});
  final OwnPlace at;

  /// The place as the reader names it: '2:255', 'Bukhari 1'.
  final String title;
  final Future<OwnText> Function(String editionId) load;

  /// The content database (TranslationText's, unused: own notes open from [OwnText]).
  final DatabaseExecutor db;

  @override
  State<OwnSection> createState() => _OwnSectionState();
}

class _OwnSectionState extends State<OwnSection> {
  Map<String, OwnText>? _base;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final base = {for (final e in ownEditions) e.id: await widget.load(e.id)};
    if (mounted) setState(() => _base = base);
  }

  @override
  Widget build(BuildContext context) {
    final base = _base;
    if (base == null) return const SizedBox.shrink();
    final edits = Edits.current;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) {
        final shown = {for (final e in ownEditions) e.id: ownShown(widget.at, e.id, base[e.id]!)};
        final missing = [
          for (final e in ownEditions)
            if (shown[e.id]!.isEmpty) e,
        ];
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            for (final e in ownEditions)
              if (!shown[e.id]!.isEmpty) ...[
                _header(context, e, base[e.id]!, shown[e.id]!),
                const SizedBox(height: 4),
                _text(context, e, shown[e.id]!),
                const SizedBox(height: 18),
              ],
            if (edits.canEdit && missing.isNotEmpty)
              Wrap(
                spacing: 8,
                textDirection: TextDirection.ltr,
                children: [
                  for (final e in missing)
                    // The button lays its icon out in the surrounding direction: left to right here, so
                    // the pencil comes before the words on the Verse screen (right to left) as well.
                    Directionality(
                      textDirection: TextDirection.ltr,
                      child: OutlinedButton.icon(
                        key: ValueKey('own_write_${e.id}'),
                        icon: const Icon(Icons.edit_outlined, size: 16),
                        label: Text('My translation: ${e.language}', textDirection: TextDirection.ltr),
                        onPressed: () => _edit(context, e, base[e.id]!, OwnText.none),
                      ),
                    ),
                ],
              ),
          ],
        );
      },
    );
  }

  String _label(OwnEdition e) => 'My translation · ${e.language}';

  Future<void> _edit(BuildContext context, OwnEdition e, OwnText base, OwnText shown) => Navigator.of(context).push(
    SlideFromRight(
      (_) =>
          OwnEditorScreen(edition: e, at: widget.at, title: '${widget.title} · ${_label(e)}', base: base, shown: shown),
    ),
  );

  Widget _header(BuildContext context, OwnEdition e, OwnText base, OwnText shown) {
    final pal = Palette.of(context);
    final style = Theme.of(context).textTheme.labelMedium;
    return Row(
      textDirection: TextDirection.ltr,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: Wrap(
            spacing: 8,
            textDirection: TextDirection.ltr,
            children: [
              Text(
                _label(e),
                textDirection: TextDirection.ltr,
                style: style?.copyWith(color: pal.accent),
              ),
              Text(
                ownStatuses[shown.status] ?? shown.status,
                key: ValueKey('own_status_${e.id}'),
                textDirection: TextDirection.ltr,
                style: Theme.of(context).textTheme.labelSmall
                    ?.copyWith(color: shown.status == 'complete' ? pal.accent : pal.ink.withAlpha(150)),
              ),
            ],
          ),
        ),
        if (Edits.current.canEdit)
          SizedBox(
            height: 20,
            width: 28,
            child: PopupMenuButton<String>(
              key: ValueKey('own_menu_${e.id}'),
              padding: EdgeInsets.zero,
              tooltip: 'Edit',
              child: const MenuDots(),
              onSelected: (choice) async {
                switch (choice) {
                  case 'edit':
                    await _edit(context, e, base, shown);
                  case 'delete':
                    if (await _confirmDelete(context)) await _delete(e, base, shown);
                }
              },
              itemBuilder: (context) => [
                PopupMenuItem(value: 'edit', child: menuItem('Edit my translation')),
                PopupMenuItem(value: 'delete', child: menuItem('Delete my translation')),
              ],
            ),
          ),
      ],
    );
  }

  Future<bool> _confirmDelete(BuildContext context) async =>
      await showDialog<bool>(
        context: context,
        builder: (context) => Directionality(
          textDirection: TextDirection.ltr,
          child: AlertDialog(
            title: const Text('Delete my translation?'),
            content: const Text('The translation and its notes go.'),
            actions: [
              TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Cancel')),
              FilledButton(
                key: const ValueKey('own_delete_confirm'),
                onPressed: () => Navigator.of(context).pop(true),
                child: const Text('Delete'),
              ),
            ],
          ),
        ),
      ) ??
      false;

  Future<void> _delete(OwnEdition e, OwnText base, OwnText shown) => Edits.current.saveOwn([
    OwnSave(widget.at.textKind, e.id, widget.at.place, base: base.text, text: '', baseStatus: base.status),
    for (final n in {...base.notes.keys, ...shown.notes.keys})
      OwnSave(widget.at.noteKind, e.id, widget.at.place, part: n, base: base.notes[n], text: ''),
  ]);

  Widget _text(BuildContext context, OwnEdition e, OwnText shown) {
    final size = Settings.of(context);
    final pal = Palette.of(context);
    return TranslationText(
      shown.text!,
      key: ValueKey('own_text_${e.id}'),
      db: widget.db,
      editionId: e.id,
      surah: 0,
      ayah: 0,
      rtl: e.rtl,
      style: e.urdu
          ? urduStyle(scale: size.englishScale, color: pal.ink)
          : TextStyle(fontSize: 16 * size.englishScale, height: 1.5, color: pal.ink),
      onNote: (n) => _showNote(context, e, n, shown.notes[n]),
    );
  }

  Future<void> _showNote(BuildContext context, OwnEdition e, String number, String? text) {
    final size = Settings.of(context);
    final pal = Palette.of(context);
    final style = e.urdu
        ? urduStyle(scale: size.englishScale, color: pal.ink)
        : TextStyle(fontSize: 16 * size.englishScale, height: 1.5, color: pal.ink);
    return showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (context) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.4,
        maxChildSize: 0.92,
        builder: (context, scroll) => Directionality(
          textDirection: TextDirection.ltr,
          child: ListView(
            key: const ValueKey('own_note_sheet'),
            controller: scroll,
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 32),
            children: [
              Text('Note $number  ·  ${widget.title}', style: Theme.of(context).textTheme.titleMedium),
              Text(_label(e), style: Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent)),
              const SizedBox(height: 12),
              for (final p in (text ?? 'This note has no text.').split('\n'))
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Text(p, textDirection: e.rtl ? TextDirection.rtl : TextDirection.ltr, style: style),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
