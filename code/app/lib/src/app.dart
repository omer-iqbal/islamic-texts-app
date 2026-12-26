import 'dart:io';

import 'package:material_ui/material_ui.dart';

import 'content.dart';
import 'edits/overlay.dart';
import 'edits/store.dart';
import 'mushaf_choice/chooser.dart';
import 'mushaf_choice/edition.dart';
import 'nav_bar.dart';
import 'perf.dart';
import 'settings.dart';
import 'home.dart';

class StudyApp extends StatefulWidget {
  const StudyApp({super.key, required this.settings});
  final Settings settings;

  @override
  State<StudyApp> createState() => _StudyAppState();
}

class _StudyAppState extends State<StudyApp> {
  final _navigator = GlobalKey<NavigatorState>();
  final _routes = TopRoute();

  /// The open content, once the home screen shows: the bar at the foot of every page needs it.
  final _content = ValueNotifier<Content?>(null);

  @override
  void dispose() {
    _content.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final settings = widget.settings;
    return ListenableBuilder(
      listenable: settings,
      builder: (context, _) => MaterialApp(
        title: 'Mushaf Study',
        navigatorKey: _navigator,
        navigatorObservers: [_routes],
        debugShowCheckedModeBanner: false,
        theme: themeFor(Palette.light, Brightness.light),
        darkTheme: themeFor(settings.theme.darkPalette, Brightness.dark),
        themeMode: settings.theme.mode,
        // Plan section 2: the whole app is laid out right to left.
        builder: (context, child) => SettingsScope(
          settings: settings,
          child: Directionality(
            textDirection: TextDirection.rtl,
            child: WithNavBar(navigator: _navigator, routes: _routes, content: _content, child: child!),
          ),
        ),
        home: StartScreen(onReady: (c) => _content.value = c),
      ),
    );
  }
}

/// Opens the content database, then shows the home screen (Quran and hadith collections). On first launch
/// this includes copying the core database out of the APK, and the reader chooses the mushaf (the
/// phone's region preselects one).
class StartScreen extends StatefulWidget {
  const StartScreen({super.key, this.onReady});

  /// Told of the open content once the home screen is up.
  final void Function(Content content)? onReady;

  @override
  State<StartScreen> createState() => _StartScreenState();
}

class _StartScreenState extends State<StartScreen> {
  late final Future<Content> _content = Content.open().then((c) async {
    await openEdits(c);
    return c;
  });
  bool _chosen = false;

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Content>(
      future: _content,
      builder: (context, snap) {
        if (snap.hasError) {
          return Scaffold(body: Center(child: Text('Could not open the content database:\n${snap.error}')));
        }
        if (!snap.hasData) return const Scaffold(body: SizedBox.shrink());
        if (!_chosen && Settings.of(context).mushafChoice == null) {
          return MushafChoiceScreen(
            content: snap.data!,
            suggested: regionDefault(WidgetsBinding.instance.platformDispatcher.locales),
            onChosen: () => setState(() => _chosen = true),
          );
        }
        Perf.afterFrame('home_since_main', Perf.sinceMain);
        WidgetsBinding.instance.addPostFrameCallback((_) => widget.onReady?.call(snap.data!));
        // Lane and the hadith database are copied in the background once home is up.
        Future.delayed(const Duration(seconds: 2), () async {
          await snap.data!.lane();
          await snap.data!.hadith();
        });
        return HomeScreen(content: snap.data!);
      },
    );
  }
}

/// Opens the reader's edits over the content (lib/src/edits/). If edits.sqlite cannot be opened,
/// the app shows its own text and offers no editing; the content still opens.
Future<void> openEdits(Content c) async {
  try {
    Edits.current = await Edits.open(
      c.db,
      await EditsStore.openDefault(),
      exportDir: Platform.isAndroid ? phoneExportDir : null,
    );
  } on Exception catch (e) {
    debugPrint('edits.sqlite: $e');
  }
}

/// New screens enter from the right edge and slide left; closing slides
/// them back out to the right (plan section 2, decided). [name]: how the bar at the foot of every page
/// knows a screen it opens itself ([TopRoute]).
class SlideFromRight<T> extends PageRouteBuilder<T> {
  SlideFromRight(WidgetBuilder builder, {String? name})
    : super(
        settings: RouteSettings(name: name),
        transitionDuration: const Duration(milliseconds: 220),
        reverseTransitionDuration: const Duration(milliseconds: 200),
        pageBuilder: (context, _, _) => builder(context),
        transitionsBuilder: (context, animation, _, child) => SlideTransition(
          position: Tween(
            begin: const Offset(1, 0),
            end: Offset.zero,
          ).chain(CurveTween(curve: Curves.easeOutCubic)).animate(animation),
          child: child,
        ),
      );
}

/// The X that closes a layer, at the top left (the end side in RTL).
List<Widget> closeAction(BuildContext context) => [
  IconButton(
    key: const ValueKey('close'),
    icon: const Icon(Icons.close),
    tooltip: 'Close',
    onPressed: () => Navigator.of(context).pop(),
  ),
];
