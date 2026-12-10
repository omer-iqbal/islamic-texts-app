import 'package:material_ui/material_ui.dart';

import 'content.dart';
import 'perf.dart';
import 'surah_list.dart';

const Color paper = Color(0xFFFFFBF0);
const Color ink = Color(0xFF1C1B17);
const Color accent = Color(0xFF2E6B4F);

class StudyApp extends StatelessWidget {
  const StudyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Mushaf Study',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: accent, surface: paper),
        scaffoldBackgroundColor: paper,
        appBarTheme: const AppBarTheme(backgroundColor: paper, foregroundColor: ink, elevation: 0),
      ),
      // Plan section 2: the whole app is laid out right to left.
      builder: (context, child) => Directionality(
        textDirection: TextDirection.rtl,
        // Keep content above Android's navigation bar (edge-to-edge is on by default).
        child: ColoredBox(color: paper, child: SafeArea(top: false, child: child!)),
      ),
      home: const StartScreen(),
    );
  }
}

/// Opens the content database, then shows the surah list. On first launch
/// this includes copying the core database out of the APK.
class StartScreen extends StatefulWidget {
  const StartScreen({super.key});

  @override
  State<StartScreen> createState() => _StartScreenState();
}

class _StartScreenState extends State<StartScreen> {
  late final Future<Content> _content = Content.open();

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Content>(
      future: _content,
      builder: (context, snap) {
        if (snap.hasError) {
          return Scaffold(body: Center(child: Text('Could not open the content database:\n${snap.error}')));
        }
        if (!snap.hasData) return const Scaffold(body: SizedBox.shrink());
        Perf.afterFrame('surah_list_since_main', Perf.sinceMain);
        // Lane is copied in the background once the list is up.
        Future.delayed(const Duration(seconds: 2), snap.data!.lane);
        return SurahListScreen(content: snap.data!);
      },
    );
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
            position: Tween(begin: const Offset(1, 0), end: Offset.zero)
                .chain(CurveTween(curve: Curves.easeOutCubic))
                .animate(animation),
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
