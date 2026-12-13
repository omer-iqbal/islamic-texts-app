import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'content.dart';
import 'hadith.dart';
import 'settings.dart';
import 'study/entry.dart';
import 'surah_list.dart';

/// The first screen: the Quran and each hadith collection, named in Arabic.
/// The Quran opens the surah list; a collection opens its list of books.
class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key, required this.content});
  final Content content;

  static const _quranAr = 'القرآن الكريم';

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    final size = Settings.of(context).arabicScale;

    Widget tile(String key, String ar, String en, VoidCallback onTap) => Card(
      key: ValueKey(key),
      elevation: 0,
      color: pal.accent.withValues(alpha: 0.06),
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 18),
          child: Row(
            children: [
              Expanded(
                child: Text(
                  ar,
                  style: TextStyle(fontFamily: 'Hafs', fontSize: 30 * size, height: 1.5, color: pal.ink),
                ),
              ),
              Text(en, textDirection: TextDirection.ltr, style: theme.bodySmall),
            ],
          ),
        ),
      ),
    );

    return Scaffold(
      appBar: AppBar(
        title: const Text('Library', textDirection: TextDirection.ltr),
        actions: [
          IconButton(
            key: const ValueKey('settings'),
            icon: const Icon(Icons.settings_outlined),
            tooltip: 'Settings',
            onPressed: () => Navigator.of(context).push(SlideFromRight((_) => SettingsScreen(content: content))),
          ),
        ],
      ),
      body: ListView(
        key: const ValueKey('home'),
        padding: const EdgeInsets.symmetric(vertical: 8),
        children: [
          tile(
            'home_quran',
            _quranAr,
            'Quran',
            () => Navigator.of(context).push(SlideFromRight((_) => SurahListScreen(content: content))),
          ),
          Card(
            key: const ValueKey('home_study'),
            elevation: 0,
            color: pal.accent.withValues(alpha: 0.06),
            margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
            child: ListTile(
              contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 6),
              leading: Icon(Icons.event_note_outlined, color: pal.accent),
              title: const Text('Study plans', textDirection: TextDirection.ltr),
              subtitle: const Text("Today's reading and reviews", textDirection: TextDirection.ltr),
              onTap: () => openStudy(context, content),
            ),
          ),
          for (final c in content.collections)
            tile(
              'home_${c.id}',
              c.nameAr,
              c.nameEn,
              () =>
                  Navigator.of(context).push(SlideFromRight((_) => CollectionScreen(content: content, collection: c))),
            ),
        ],
      ),
    );
  }
}
