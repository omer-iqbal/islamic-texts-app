import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'arabic.dart';
import 'content.dart';
import 'mushaf.dart';
import 'search.dart';
import 'settings.dart';

class SurahListScreen extends StatefulWidget {
  const SurahListScreen({super.key, required this.content});
  final Content content;

  @override
  State<SurahListScreen> createState() => _SurahListScreenState();
}

class _SurahListScreenState extends State<SurahListScreen> {
  final _search = TextEditingController();
  String _query = '';

  Content get content => widget.content;

  List<Surah> get _visible {
    final q = Query.parse(_query);
    return switch (q) {
      NameQuery(:final text) when text.isEmpty => content.surahs,
      NameQuery(:final text) => content.surahs.where((s) {
        final a = arabicMatch(text), l = latinMatch(text);
        return (a.isNotEmpty && arabicMatch(s.nameAr).contains(a)) ||
            (l.isNotEmpty && (latinMatch(s.nameLatin).contains(l) || latinMatch(s.nameEn).contains(l)));
      }).toList(),
      SurahQuery(:final surah) => content.surahs.where((s) => s.id == surah).toList(),
      _ => content.surahs,
    };
  }

  Future<void> _openPage(int page, {String? ayah}) async {
    if (page < 1 || page > 604) return;
    await Navigator.of(context).push(SlideFromRight((_) => MushafScreen(content: content, page: page, ayah: ayah)));
    setState(() {}); // "continue reading" may have changed
  }

  Future<void> _submit(String raw) async {
    final q = Query.parse(raw);
    switch (q) {
      case VerseQuery(:final surah, :final ayah):
        final page = await content.pageOfAyah(surah, ayah);
        if (page > 0) await _openPage(page, ayah: '$surah:$ayah');
      case PageQuery(:final page):
        await _openPage(page);
      case SurahQuery() || NameQuery():
        final v = _visible;
        if (v.length == 1) await _openPage(v.first.startPage);
    }
  }

  @override
  Widget build(BuildContext context) {
    final visible = _visible;
    final last = content.lastPage;
    final accent = Palette.of(context).accent;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Quran'),
        actions: [
          IconButton(
            key: const ValueKey('settings'),
            icon: const Icon(Icons.settings_outlined),
            tooltip: 'Settings',
            onPressed: () => Navigator.of(context).push(SlideFromRight((_) => const SettingsScreen())),
          ),
        ],
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(60),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 8),
            child: TextField(
              key: const ValueKey('search'),
              controller: _search,
              textInputAction: TextInputAction.go,
              decoration: const InputDecoration(
                hint: Text('2:255  ·  p 50  ·  surah name', textDirection: TextDirection.ltr),
                prefixIcon: Icon(Icons.search),
                isDense: true,
                border: OutlineInputBorder(),
              ),
              onChanged: (v) => setState(() => _query = v),
              onSubmitted: _submit,
            ),
          ),
        ),
      ),
      body: ListView.builder(
        key: const ValueKey('surah_list'),
        itemCount: visible.length + (last != null && _query.isEmpty ? 1 : 0),
        itemExtent: 76,
        itemBuilder: (context, i) {
          if (last != null && _query.isEmpty) {
            if (i == 0) {
              return ListTile(
                key: const ValueKey('continue'),
                leading: Icon(Icons.bookmark, color: accent),
                title: Text('Continue reading: page $last'),
                onTap: () => _openPage(last),
              );
            }
            i -= 1;
          }
          final s = visible[i];
          return ListTile(
            key: ValueKey('surah_${s.id}'),
            leading: CircleAvatar(
              radius: 16,
              backgroundColor: accent.withValues(alpha: 0.1),
              child: Text('${s.id}', style: TextStyle(fontSize: 13, color: accent)),
            ),
            title: Text(s.nameAr, style: const TextStyle(fontFamily: 'Hafs', fontSize: 22, height: 1.3)),
            subtitle: Text(
              '${s.nameLatin} · ${s.nameEn}\n${s.ayahCount} ayahs · ${s.meccan ? 'Meccan' : 'Medinan'} · page ${s.startPage}',
              textDirection: TextDirection.ltr,
              textAlign: TextAlign.right,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            onTap: () => _openPage(s.startPage),
          );
        },
      ),
    );
  }
}
