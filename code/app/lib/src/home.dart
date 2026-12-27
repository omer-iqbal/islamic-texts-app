import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'library/library.dart';
import 'page_bar.dart';
import 'settings.dart';
import 'study/entry.dart';
import 'surah_list.dart';

/// The first screen: the Quran, then the categories of the other books (library/), then the study plans (the user, 2026-12-26). The Quran opens
/// the surah list; a category, the list of its books.
class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key, required this.content});
  final Content content;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;

    Widget tile(String key, String name, VoidCallback onTap) => Card(
      key: ValueKey(key),
      elevation: 0,
      color: pal.accent.withValues(alpha: 0.06),
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 20),
          child: Text(name, textDirection: TextDirection.ltr, textAlign: TextAlign.left, style: theme.titleMedium),
        ),
      ),
    );

    return Scaffold(
      appBar: const PageBar(title: Text('Library', textDirection: TextDirection.ltr), back: false),
      body: ListView(
        key: const ValueKey('home'),
        padding: const EdgeInsets.symmetric(vertical: 8),
        children: [
          tile(
            'home_quran',
            'Quran',
            () => Navigator.of(context).push(SlideFromRight((_) => SurahListScreen(content: content))),
          ),
          for (final c in BookCategory.values)
            if (c.inBuild(content))
              tile(
                'home_category_${c.name}',
                c.en,
                () => Navigator.of(context).push(SlideFromRight((_) => CategoryScreen(content: content, category: c))),
              ),
          studyHome(content),
        ],
      ),
    );
  }
}
