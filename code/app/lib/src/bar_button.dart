/// A button a page adds to the bar at the foot of the app (nav_bar.dart), so that it takes no room from the page:
/// a study plan's Done on the last page of a reading (the user, 2026-12-27).
library;

import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:flutter/scheduler.dart';
import 'package:material_ui/material_ui.dart';

import 'settings.dart';

/// One choice of a [BarButton]'s menu.
class BarChoice {
  const BarChoice(this.id, this.label, this.icon, this.onTap);
  final String id, label;
  final IconData icon;
  final VoidCallback onTap;
}

/// A tap does [onTap]; a long press lists [choices] over the button, the last one nearest the finger.
class BarButton {
  const BarButton({
    required this.id,
    required this.label,
    required this.icon,
    required this.onTap,
    this.choices = const [],
  });
  final String id, label;
  final IconData icon;
  final VoidCallback onTap;
  final List<BarChoice> choices;
}

/// The button now offered, by which page and by which widget on it.
class OfferedButton {
  const OfferedButton(this.owner, this.route, this.button);
  final Object owner;
  final Route<dynamic>? route;
  final BarButton button;
}

/// Sets [n] now, or right after the frame while one is being built.
void setAfterBuild<T>(ValueNotifier<T> n, T Function() value) {
  if (SchedulerBinding.instance.schedulerPhase == SchedulerPhase.persistentCallbacks) {
    SchedulerBinding.instance.addPostFrameCallback((_) => n.value = value());
  } else {
    n.value = value();
  }
}

/// Holds the button offered. A page that closes together with the bar takes its button back after the bar has gone.
class BarButtonPlace extends ValueNotifier<OfferedButton?> {
  BarButtonPlace() : super(null);
  bool _gone = false;

  @override
  set value(OfferedButton? v) {
    if (!_gone) super.value = v;
  }

  @override
  void dispose() {
    _gone = true;
    super.dispose();
  }
}

/// Where pages find the place for their button; the bar puts it over the app's navigator.
class BarButtonScope extends InheritedWidget {
  const BarButtonScope({super.key, required this.offered, required super.child});
  final BarButtonPlace offered;

  @override
  bool updateShouldNotify(BarButtonScope old) => old.offered != offered;
}

/// Offers [button] to the bar for as long as this widget stands (null: none). The bar shows it while the page it is on
/// is the one in front.
class OffersBarButton extends StatefulWidget {
  const OffersBarButton({super.key, required this.button, required this.child});
  final BarButton? button;
  final Widget child;

  @override
  State<OffersBarButton> createState() => _OffersBarButtonState();
}

class _OffersBarButtonState extends State<OffersBarButton> {
  BarButtonPlace? _offered;
  Route<dynamic>? _route;

  void _offer() {
    final n = _offered;
    if (n == null) return;
    setAfterBuild(n, () {
      final b = widget.button;
      if (mounted && b != null) return OfferedButton(this, _route, b);
      return n.value?.owner == this ? null : n.value; // another page's button stays
    });
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _offered = context.dependOnInheritedWidgetOfExactType<BarButtonScope>()?.offered;
    _route = ModalRoute.of(context);
    _offer();
  }

  @override
  void didUpdateWidget(OffersBarButton old) {
    super.didUpdateWidget(old);
    _offer();
  }

  @override
  void dispose() {
    final n = _offered;
    if (n != null) {
      SchedulerBinding.instance.addPostFrameCallback((_) {
        if (n.value?.owner == this) n.value = null;
      });
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

/// The offered button as the bar draws it.
class BarButtonView extends StatelessWidget {
  const BarButtonView({super.key, required this.button, required this.navigator});
  final BarButton button;
  final GlobalKey<NavigatorState> navigator;

  /// The choices, over the button. The bar is outside the navigator, which draws them.
  Future<void> _choose(BuildContext context) async {
    final box = context.findRenderObject()! as RenderBox;
    final over = navigator.currentState!.overlay!.context.findRenderObject()! as RenderBox;
    final at = over.globalToLocal(box.localToGlobal(Offset.zero)) & box.size;
    final chosen = await showMenu<BarChoice>(
      context: navigator.currentState!.context,
      // Its foot at the button's head: a menu that starts there is moved up to fit.
      position: RelativeRect.fromLTRB(at.left, over.size.height, over.size.width - at.right, 0),
      items: [
        for (final c in button.choices)
          PopupMenuItem(
            key: ValueKey(c.id),
            value: c,
            child: Row(
              textDirection: TextDirection.ltr,
              children: [
                Icon(c.icon, size: 22),
                const SizedBox(width: 14),
                Text(c.label, textDirection: TextDirection.ltr),
              ],
            ),
          ),
      ],
    );
    chosen?.onTap();
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final ink = ThemeData.estimateBrightnessForColor(pal.accent) == Brightness.dark ? Colors.white : Colors.black;
    final more = button.choices.isNotEmpty;
    return Semantics(
      button: true,
      label: button.label,
      onLongPressHint: more ? 'other ratings' : null,
      excludeSemantics: true,
      onTap: button.onTap,
      onLongPress: more ? () => _choose(context) : null,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 6),
        child: Material(
          color: pal.accent,
          borderRadius: BorderRadius.circular(18),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            key: ValueKey(button.id),
            onTap: button.onTap,
            onLongPress: more ? () => _choose(context) : null,
            child: SizedBox(
              height: 36,
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    textDirection: TextDirection.ltr,
                    children: [
                      Icon(button.icon, size: 20, color: ink),
                      const SizedBox(width: 6),
                      Text(
                        button.label,
                        textDirection: TextDirection.ltr,
                        style: TextStyle(color: ink, fontSize: 15, fontWeight: FontWeight.w600),
                      ),
                      // There is more behind a long press.
                      if (more) Icon(Icons.expand_less, size: 18, color: ink),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Builds with the button to show: the one offered by the page [page] in front, or null.
class OfferedBuilder extends StatelessWidget {
  const OfferedBuilder({super.key, required this.offered, required this.page, required this.builder});
  final ValueListenable<OfferedButton?> offered;
  final ValueListenable<Route<dynamic>?> page;
  final Widget Function(BuildContext context, BarButton? button) builder;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: Listenable.merge([offered, page]),
    builder: (context, _) {
      final o = offered.value;
      return builder(context, o != null && o.route == page.value ? o.button : null);
    },
  );
}
