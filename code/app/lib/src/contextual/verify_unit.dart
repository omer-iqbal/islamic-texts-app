import 'package:material_ui/material_ui.dart';

import '../edits/label.dart';
import '../edits/overlay.dart';
import '../settings.dart';

/// At the end of a ruku in the Contextual view: marks its translations verified in one go (the user,
/// 2026-12-26). A dialog asks which of the translations shown were checked against their printed copy; a verse
/// is verified with its notes, as on the Verse screen. Once all are, it says so instead.
class VerifyUnit extends StatelessWidget {
  const VerifyUnit({super.key, required this.name, required this.title, required this.translations});

  /// What the unit is called: 'ruku'.
  final String name;

  /// Which one it is: 'Ruku 12 · al-Baqarah 75–82'.
  final String title;

  /// Each translation shown: its name and its verses in this unit.
  final List<(String, List<Passage>)> translations;

  static bool _open(Passage p) => Edits.current.stateAt(p.kind, p.editionId, p.place).verified == null;

  Future<void> _ask(BuildContext context) async {
    final chosen = await showDialog<List<Passage>>(
      context: context,
      builder: (_) => _Choice(title: title, translations: translations),
    );
    if (chosen == null || chosen.isEmpty || !context.mounted) return;
    await verifyPassages(context, chosen, undo: true);
  }

  @override
  Widget build(BuildContext context) {
    final edits = Edits.current;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) {
        final all = [for (final (_, verses) in translations) ...verses];
        if (all.isEmpty || !edits.canEdit) return const SizedBox.shrink();
        final accent = Palette.of(context).accent;
        return Padding(
          padding: const EdgeInsets.only(top: 16),
          child: Center(
            child: all.any(_open)
                ? OutlinedButton.icon(
                    key: const ValueKey('verify_unit'),
                    onPressed: () => _ask(context),
                    icon: const Icon(Icons.verified_outlined, size: 18),
                    label: Text('Verify this $name', textDirection: TextDirection.ltr),
                  )
                : Row(
                    key: const ValueKey('unit_verified'),
                    mainAxisSize: MainAxisSize.min,
                    textDirection: TextDirection.ltr,
                    children: [
                      Icon(Icons.verified_outlined, size: 18, color: accent),
                      const SizedBox(width: 6),
                      Text(
                        'All of this $name is verified',
                        textDirection: TextDirection.ltr,
                        style: TextStyle(color: accent),
                      ),
                    ],
                  ),
          ),
        );
      },
    );
  }
}

/// Which translations of the unit were checked. The only one is ticked already.
class _Choice extends StatefulWidget {
  const _Choice({required this.title, required this.translations});
  final String title;
  final List<(String, List<Passage>)> translations;

  @override
  State<_Choice> createState() => _ChoiceState();
}

class _ChoiceState extends State<_Choice> {
  late final List<List<Passage>> _left = [
    for (final (_, verses) in widget.translations) verses.where(VerifyUnit._open).toList(),
  ];
  late final Set<int> _ticked = {
    if (_left.where((l) => l.isNotEmpty).length == 1) _left.indexWhere((l) => l.isNotEmpty),
  };

  String _count(int i) {
    final all = widget.translations[i].$2, left = _left[i];
    if (left.isEmpty) return 'Verified';
    final notes = left.any((p) => p.withNotes) ? ', with their notes' : '';
    final verses = left.length == all.length ? '${all.length}' : '${left.length} left of ${all.length}';
    return '$verses ${all.length == 1 ? 'verse' : 'verses'}$notes';
  }

  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: AlertDialog(
      title: const Text('Verified against the print'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(widget.title, key: const ValueKey('verify_unit_title')),
            const SizedBox(height: 8),
            for (final (i, (name, verses)) in widget.translations.indexed)
              CheckboxListTile(
                key: ValueKey('verify_unit_${verses.first.editionId}'),
                contentPadding: EdgeInsets.zero,
                controlAffinity: ListTileControlAffinity.leading,
                title: Text(name),
                subtitle: Text(_count(i)),
                value: _left[i].isEmpty || _ticked.contains(i),
                onChanged: _left[i].isEmpty
                    ? null
                    : (on) => setState(() => on ?? false ? _ticked.add(i) : _ticked.remove(i)),
              ),
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton(
          key: const ValueKey('verify_unit_ok'),
          onPressed: _ticked.isEmpty
              ? null
              : () => Navigator.of(context).pop([for (final i in _ticked.toList()..sort()) ..._left[i]]),
          child: const Text('Verified'),
        ),
      ],
    ),
  );
}
