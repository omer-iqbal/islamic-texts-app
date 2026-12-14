import 'package:material_ui/material_ui.dart';

import '../content.dart';
import '../settings.dart';
import 'edition.dart';

/// Font family of a mushaf's Unicode text, for previews: KFGQPC Hafs for the
/// Madinah text, Indopak Nastaleeq for the IndoPak text.
String previewFont(MushafEdition e) => e == MushafEdition.indopak ? 'IndoPak' : 'Hafs';

/// First launch: the reader chooses the mushaf, the region's choice
/// preselected (code/docs/indopak-mushaf.md). [onChosen] runs once the choice
/// is saved.
class MushafChoiceScreen extends StatefulWidget {
  const MushafChoiceScreen({super.key, required this.content, required this.suggested, required this.onChosen});
  final Content content;
  final MushafEdition suggested;
  final VoidCallback onChosen;

  @override
  State<MushafChoiceScreen> createState() => _MushafChoiceScreenState();
}

class _MushafChoiceScreenState extends State<MushafChoiceScreen> {
  late MushafEdition _choice = widget.suggested;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Directionality(
          textDirection: TextDirection.ltr,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(20, 32, 20, 24),
            children: [
              Text('Which mushaf do you read?', style: theme.textTheme.headlineSmall),
              const SizedBox(height: 8),
              Text(
                'The Quran\'s pages are shown as in this printed mushaf. You can change it later in Settings.',
                style: theme.textTheme.bodyMedium,
              ),
              const SizedBox(height: 24),
              for (final e in MushafEdition.values)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: _EditionCard(
                    edition: e,
                    content: widget.content,
                    selected: e == _choice,
                    suggested: e == widget.suggested,
                    onTap: () => setState(() => _choice = e),
                  ),
                ),
              const SizedBox(height: 12),
              FilledButton(
                key: const ValueKey('mushaf_continue'),
                onPressed: () {
                  Settings.of(context).mushaf = _choice;
                  widget.onChosen();
                },
                child: const Text('Continue'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _EditionCard extends StatelessWidget {
  const _EditionCard({
    required this.edition,
    required this.content,
    required this.selected,
    required this.suggested,
    required this.onTap,
  });
  final MushafEdition edition;
  final Content content;
  final bool selected, suggested;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context);
    return Material(
      color: selected ? pal.accent.withValues(alpha: 0.10) : Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: selected ? pal.accent : theme.dividerColor, width: selected ? 2 : 1),
      ),
      child: InkWell(
        key: ValueKey('mushaf_${edition.name}'),
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(selected ? Icons.radio_button_checked : Icons.radio_button_unchecked, color: pal.accent),
                  const SizedBox(width: 10),
                  Expanded(child: Text(edition.label, style: theme.textTheme.titleMedium)),
                  if (suggested)
                    Text('Suggested for your region', style: theme.textTheme.labelSmall?.copyWith(color: pal.accent)),
                ],
              ),
              const SizedBox(height: 4),
              Padding(
                padding: const EdgeInsets.only(left: 34),
                child: Text(edition.description, style: theme.textTheme.bodySmall),
              ),
              const SizedBox(height: 12),
              FutureBuilder<String>(
                future: content.basmalaText(edition),
                builder: (context, snap) => SizedBox(
                  height: 56,
                  child: Center(
                    child: Text(
                      snap.data ?? '',
                      key: ValueKey('mushaf_preview_${edition.name}'),
                      textDirection: TextDirection.rtl,
                      maxLines: 1,
                      softWrap: false,
                      overflow: TextOverflow.fade,
                      style: TextStyle(fontFamily: previewFont(edition), fontSize: 26, color: pal.ink, height: 1.6),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The Settings row: which mushaf the pages are shown in.
class MushafChoiceControl extends StatelessWidget {
  const MushafChoiceControl({super.key});

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Mushaf', style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: 8),
        SegmentedButton<MushafEdition>(
          key: const ValueKey('mushaf_setting'),
          segments: [
            for (final e in MushafEdition.values)
              ButtonSegment(value: e, label: Text(e == MushafEdition.madinah ? 'Madinah' : e.label)),
          ],
          selected: {s.mushaf},
          onSelectionChanged: (v) => s.mushaf = v.first,
        ),
        const SizedBox(height: 6),
        Text(s.mushaf.description, style: Theme.of(context).textTheme.bodySmall),
      ],
    );
  }
}
