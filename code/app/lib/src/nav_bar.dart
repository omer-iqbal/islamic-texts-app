/// The bar at the foot of every page: Home, Search and Settings (the user, 2026-12-26). It stands outside the
/// app's navigator, so no screen draws it itself and a new screen has it too. While the keyboard is up it is
/// not shown, to leave the room for what is typed.
library;

import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'keyboard_gap.dart';
import 'search/search_screen.dart';
import 'settings.dart';

const _searchRoute = 'search', _settingsRoute = 'settings';

/// Keeps the navigator's top route, for the bar: Search or Settings is not opened again over itself, and Home
/// asks the screen on top before it closes it.
class TopRoute extends NavigatorObserver {
  final _stack = <Route<dynamic>>[];
  Route<dynamic>? get top => _stack.lastOrNull;

  @override
  void didPush(Route<dynamic> route, Route<dynamic>? previousRoute) => _stack.add(route);

  @override
  void didPop(Route<dynamic> route, Route<dynamic>? previousRoute) => _stack.remove(route);

  @override
  void didRemove(Route<dynamic> route, Route<dynamic>? previousRoute) => _stack.remove(route);

  @override
  void didReplace({Route<dynamic>? newRoute, Route<dynamic>? oldRoute}) {
    final i = oldRoute == null ? -1 : _stack.indexOf(oldRoute);
    if (newRoute != null) i < 0 ? _stack.add(newRoute) : _stack[i] = newRoute;
  }
}

/// Closes every screen over Home. One that asks before it closes (an editor with unsaved typing) is asked, and
/// stays with its question.
void goHome(NavigatorState navigator, TopRoute routes) {
  while (navigator.canPop()) {
    final top = routes.top;
    if (top == null || top.popDisposition == RoutePopDisposition.doNotPop) {
      navigator.maybePop();
      return;
    }
    navigator.pop();
  }
}

/// [child] (the navigator) with the bar under it, both above Android's own navigation bar (edge-to-edge is on
/// by default).
class WithNavBar extends StatelessWidget {
  const WithNavBar({
    super.key,
    required this.navigator,
    required this.routes,
    required this.content,
    required this.child,
  });
  final GlobalKey<NavigatorState> navigator;
  final TopRoute routes;

  /// Null until the home screen is up: no bar before that.
  final ValueListenable<Content?> content;
  final Widget child;

  void _open(String name, WidgetBuilder screen) {
    if (routes.top?.settings.name == name) return;
    navigator.currentState!.push(SlideFromRight(screen, name: name));
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final keyboard = MediaQuery.viewInsetsOf(context).bottom > 0;
    return ValueListenableBuilder<Content?>(
      valueListenable: content,
      builder: (context, c, _) {
        final bar = c != null && !keyboard;
        return ColoredBox(
          color: bar ? pal.bar : pal.paper,
          child: SafeArea(
            top: false,
            child: Column(
              children: [
                Expanded(child: KeyboardGapGuard(child: child)),
                if (bar) _bar(context, c),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _bar(BuildContext context, Content c) {
    // No tooltips: they need the navigator's overlay, and the bar is outside it.
    Widget button(String key, IconData icon, String label, VoidCallback onTap) => Expanded(
      child: Semantics(
        button: true,
        label: label,
        excludeSemantics: true,
        child: InkWell(
          key: ValueKey(key),
          onTap: onTap,
          child: SizedBox(height: 48, child: Icon(icon, color: Palette.of(context).ink)),
        ),
      ),
    );
    return Material(
      key: const ValueKey('nav_bar'),
      color: Palette.of(context).bar,
      child: Row(
        textDirection: TextDirection.ltr,
        children: [
          button('nav_home', Icons.home_outlined, 'Home', () => goHome(navigator.currentState!, routes)),
          button('nav_search', Icons.search, 'Search', () => _open(_searchRoute, (_) => SearchScreen(content: c))),
          button(
            'nav_settings',
            Icons.settings_outlined,
            'Settings',
            () => _open(_settingsRoute, (_) => SettingsScreen(content: c)),
          ),
        ],
      ),
    );
  }
}
