import 'package:material_ui/material_ui.dart';

/// A window with fields to write in. In split screen the keyboard leaves it a strip of the app, some 220 pixels high:
/// there its title is small, its margins go, and what does not fit scrolls, so that the field written in is seen.
class FormDialog extends StatelessWidget {
  const FormDialog({super.key, required this.title, required this.fields, required this.actions});
  final String title;
  final List<Widget> fields, actions;

  /// The height below which it is set small.
  static const low = 420.0;

  @override
  Widget build(BuildContext context) {
    final small = MediaQuery.sizeOf(context).height - MediaQuery.viewInsetsOf(context).bottom < low;
    return Directionality(
      textDirection: TextDirection.ltr,
      child: AlertDialog(
        scrollable: true,
        insetPadding: small ? const EdgeInsets.symmetric(horizontal: 16, vertical: 4) : null,
        titlePadding: small ? const EdgeInsets.fromLTRB(20, 10, 20, 2) : null,
        contentPadding: small ? const EdgeInsets.fromLTRB(20, 0, 20, 4) : null,
        actionsPadding: small ? const EdgeInsets.fromLTRB(16, 0, 16, 4) : null,
        title: Text(title, style: small ? Theme.of(context).textTheme.titleMedium : null),
        content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: fields),
        actions: actions,
      ),
    );
  }
}
