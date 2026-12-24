import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'arabic.dart';
import 'content.dart';
import 'contextual/quran_open.dart';
import 'search.dart';
import 'settings.dart';
import 'surah_art.dart';

/// The surahs a search shows: those whose Arabic, Latin or English name has the words, or the one with the
/// number; all of them for an ayah or a page.
List<Surah> surahsFor(List<Surah> surahs, Query q) => switch (q) {
  NameQuery(:final text) when text.isEmpty => surahs,
  NameQuery(:final text) => surahs.where((s) {
    final a = arabicMatch(text), l = latinMatch(text);
    return (a.isNotEmpty && arabicMatch(s.nameAr).contains(a)) ||
        (l.isNotEmpty && (latinMatch(s.nameLatin).contains(l) || latinMatch(s.nameEn).contains(l)));
  }).toList(),
  SurahQuery(:final surah) => surahs.where((s) => s.id == surah).toList(),
  _ => surahs,
};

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

  List<Surah> get _visible => surahsFor(content.surahs, Query.parse(_query));

  /// Opens the Quran in the view chosen in Settings (page or Contextual).
  Future<void> _open({required int page, int? surah, int? ayah, bool mark = false}) async {
    if (page < 1 || page > content.edition.pageCount) return; // 604 Madinah, 610 IndoPak pages
    await openQuran(context, content, page: page, surah: surah, ayah: ayah, mark: mark);
    if (mounted) setState(() {}); // "continue reading" may have changed
  }

  Future<void> _submit(String raw) async {
    final q = Query.parse(raw);
    switch (q) {
      case VerseQuery(:final surah, :final ayah):
        final page = await content.pageOfAyah(surah, ayah);
        if (page > 0) await _open(page: page, surah: surah, ayah: ayah, mark: true);
      case PageQuery(:final page):
        await _open(page: page);
      case SurahQuery() || NameQuery():
        final v = _visible;
        if (v.length == 1) await _open(page: content.startPage(v.first), surah: v.first.id);
    }
  }

  @override
  Widget build(BuildContext context) {
    final visible = _visible;
    final last = continueReading(context, content);
    final accent = Palette.of(context).accent;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text('Quran'),
        actions: [
          IconButton(
            key: const ValueKey('settings'),
            icon: const Icon(Icons.settings_outlined),
            tooltip: 'Settings',
            onPressed: () async {
              await Navigator.of(context).push(SlideFromRight((_) => SettingsScreen(content: content)));
              if (mounted) setState(() {}); // the reading view may have changed
            },
          ),
          ...closeAction(context),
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
        itemExtent: 84,
        itemBuilder: (context, i) {
          if (last != null && _query.isEmpty) {
            if (i == 0) {
              return ListTile(
                key: const ValueKey('continue'),
                leading: Icon(Icons.bookmark, color: accent),
                title: Text('Continue reading: ${last.label}'),
                onTap: () async {
                  await openContinue(context, content, last);
                  if (mounted) setState(() {});
                },
              );
            }
            i -= 1;
          }
          final s = visible[i];
          // In RTL: number, the name in calligraphy, then the details at the far (left) end.
          return InkWell(
            key: ValueKey('surah_${s.id}'),
            onTap: () => _open(page: content.startPage(s), surah: s.id),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14),
              child: Row(
                children: [
                  SurahNumber(s.id),
                  const SizedBox(width: 14),
                  SurahName(s.id, s.nameAr, size: 40),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      // Not Meccan or Medinan, the ayah count or the start page: the scholars differ on them
                      // and the app has no source to cite (the user, 2026-12-23).
                      '${s.nameLatin}\n${s.nameEn}',
                      textDirection: TextDirection.ltr,
                      textAlign: TextAlign.left,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(height: 1.35),
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}
