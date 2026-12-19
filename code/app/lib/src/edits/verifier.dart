/// Who verifies on this phone: asked once, before the first verification, and kept in
/// edits.sqlite so that each verification records its person (code/docs/word-matching.md).
library;

import 'package:material_ui/material_ui.dart';

import 'overlay.dart';
import 'store.dart';

/// A person id suggested from a name: its first word, letters and digits only, lower case.
String suggestId(String name) {
  final first = name.trim().toLowerCase().split(RegExp(r'\s+')).first;
  final id = first.replaceAll(RegExp(r'[^a-z0-9-]'), '');
  return RegExp(r'^[a-z]').hasMatch(id) ? (id.length > 32 ? id.substring(0, 32) : id) : '';
}

/// Asks for the verifier's name and id. Returns null if cancelled.
Future<Verifier?> askVerifier(BuildContext context, [Verifier? current]) =>
    showDialog<Verifier>(context: context, builder: (_) => _VerifierDialog(current));

/// Makes sure the phone knows who verifies, asking if it does not. False: the reader cancelled.
Future<bool> ensureVerifier(BuildContext context) async {
  final edits = Edits.current;
  if (edits.verifier != null) return true;
  final v = await askVerifier(context);
  if (v == null) return false;
  await edits.setVerifier(v);
  return true;
}

class _VerifierDialog extends StatefulWidget {
  const _VerifierDialog(this.current);
  final Verifier? current;

  @override
  State<_VerifierDialog> createState() => _VerifierDialogState();
}

class _VerifierDialogState extends State<_VerifierDialog> {
  late final _name = TextEditingController(text: widget.current?.name ?? '');
  late final _id = TextEditingController(text: widget.current?.id ?? '');
  late bool _idTouched = widget.current != null;
  String? _problem;

  @override
  void dispose() {
    _name.dispose();
    _id.dispose();
    super.dispose();
  }

  void _ok() {
    final v = Verifier(_id.text.trim(), _name.text.trim());
    if (v.name.isEmpty || !Verifier.idPattern.hasMatch(v.id)) {
      setState(() => _problem = 'Write your name, and a short id: a-z first, then a-z, 0-9 or -.');
      return;
    }
    Navigator.of(context).pop(v);
  }

  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: AlertDialog(
      title: const Text('Who verifies'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Each verification records who checked it.'),
          const SizedBox(height: 12),
          TextField(
            key: const ValueKey('verifier_name'),
            controller: _name,
            autofocus: true,
            decoration: const InputDecoration(labelText: 'Your name'),
            onChanged: (v) {
              if (!_idTouched) _id.text = suggestId(v);
            },
          ),
          TextField(
            key: const ValueKey('verifier_id'),
            controller: _id,
            enabled: widget.current == null, // an id is permanent: earlier verifications point to it
            decoration: const InputDecoration(labelText: 'Short id (permanent)'),
            onChanged: (_) => _idTouched = true,
          ),
          if (_problem != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                _problem!,
                key: const ValueKey('verifier_problem'),
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
        ],
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton(key: const ValueKey('verifier_ok'), onPressed: _ok, child: const Text('OK')),
      ],
    ),
  );
}

/// The Settings row: who verifies on this phone, and a way to change the name.
class VerifierControl extends StatelessWidget {
  const VerifierControl({super.key});

  @override
  Widget build(BuildContext context) {
    final edits = Edits.current;
    return ListenableBuilder(
      listenable: edits,
      builder: (context, _) {
        final v = edits.verifier;
        return ListTile(
          key: const ValueKey('verifier_tile'),
          contentPadding: EdgeInsets.zero,
          title: const Text('Who verifies'),
          subtitle: Text(v == null ? 'Asked at your first verification' : '${v.name} (${v.id})'),
          trailing: const Icon(Icons.edit_outlined),
          onTap: () async {
            final n = await askVerifier(context, v);
            if (n != null) await edits.setVerifier(n);
          },
        );
      },
    );
  }
}
