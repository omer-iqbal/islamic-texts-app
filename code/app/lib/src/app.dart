import 'dart:io';

import 'package:material_ui/material_ui.dart';

import 'content.dart';
import 'edits/overlay.dart';
import 'edits/store.dart';
import 'mushaf_choice/chooser.dart';
import 'mushaf_choice/edition.dart';
import 'perf.dart';
import 'settings.dart';
import 'home.dart';

class StudyApp extends StatelessWidget {
  const StudyApp({super.key, required this.settings});
  final Settings settings;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: settings,
      builder: (context, _) => MaterialApp(
        title: 'Mushaf Study',
        debugShowCheckedModeBanner: false,
        theme: themeFor(Palette.light, Brightness.light),
        darkTheme: themeFor(Palette.dark, Brightness.dark),
        themeMode: settings.themeMode,
        // Plan section 2: the whole app is laid out right to left.
        builder: (context, child) => SettingsScope(
          settings: settings,
          child: Directionality(
            textDirection: TextDirection.rtl,
            // Keep content above Android's navigation bar (edge-to-edge is on by default).
            child: ColoredBox(
              color: Palette.of(context).paper,
              child: SafeArea(top: false, child: child!),
            ),
          ),
        ),
        home: const StartScreen(),
      ),
    );
  }
}

/// Opens the content database, then shows the home screen (Quran and hadith collections). On first launch
/// this includes copying the core database out of the APK, and the reader chooses the mushaf (the
/// phone's region preselects one).
class StartScreen extends StatefulWidget {
  const StartScreen({super.key});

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
/// them back out to the right (plan section 2, decided).
class SlideFromRight<T> extends PageRouteBuilder<T> {
  SlideFromRight(WidgetBuilder builder)
    : super(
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
