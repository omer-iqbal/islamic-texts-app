import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';

/// Gives the page its whole height back when the keyboard has gone and its room is still kept free: after an
/// edit was saved, the page under it stayed cut at the keyboard's height (the user's Galaxy A16, 2026-12-26).
/// When the keyboard's animation ends, Flutter lays the page out for the insets it saved as the animation
/// began, not for the ones Android has by then. So when no text field has the focus and the room is still
/// kept a moment later, this asks Android for the insets again (MainActivity.kt).
class KeyboardGapGuard extends StatefulWidget {
  const KeyboardGapGuard({super.key, required this.child});
  final Widget child;

  static const channel = MethodChannel('mushaf_study/window');

  /// Longer than the keyboard takes to close.
  static const wait = Duration(milliseconds: 600);

  /// How often it is asked in a row, if the room stays.
  static const tries = 5;

  @override
  State<KeyboardGapGuard> createState() => _KeyboardGapGuardState();
}

class _KeyboardGapGuardState extends State<KeyboardGapGuard> {
  Timer? _timer;
  int _asked = 0;
  bool _room = false;

  bool get _typing =>
      FocusManager.instance.primaryFocus?.context?.findAncestorWidgetOfExactType<EditableText>() != null;

  @override
  void initState() {
    super.initState();
    FocusManager.instance.addListener(_check);
  }

  @override
  void dispose() {
    FocusManager.instance.removeListener(_check);
    _timer?.cancel();
    super.dispose();
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _room = MediaQuery.viewInsetsOf(context).bottom > 0;
    _check();
  }

  /// Starts to wait when the room is kept and nothing is typed in; else stops.
  void _check() {
    if (!_room || _typing) {
      _timer?.cancel();
      _timer = null;
      _asked = 0;
    } else if (_asked < KeyboardGapGuard.tries) {
      _timer ??= Timer(KeyboardGapGuard.wait, _ask);
    }
  }

  Future<void> _ask() async {
    _timer = null;
    _asked++;
    try {
      await SystemChannels.textInput.invokeMethod<void>('TextInput.hide'); // nothing to type in: no keyboard
      await KeyboardGapGuard.channel.invokeMethod<void>('refreshInsets');
    } on MissingPluginException {
      return; // not Android
    }
    if (mounted) _check();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
