/// The search that every page's bar opens (nav_bar.dart): what is typed is looked up at once, and a tap on a
/// result jumps there. Back from there returns to the page the search was opened from.
library;

import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../content.dart';
import '../hadith.dart';
import '../settings.dart';
import 'places.dart';

class SearchScreen extends StatefulWidget {
  const SearchScreen({super.key, required this.content});
  final Content content;

  @override
  State<SearchScreen> createState() => _SearchScreenState();
}

/// What was last searched for, until the app is closed: the search opens with it, selected, so that the next
/// result is a tap away and typing replaces it.
String _last = '';

class _SearchScreenState extends State<SearchScreen> {
  final _text = TextEditingController(text: _last)
    ..selection = TextSelection(baseOffset: 0, extentOffset: _last.length);
  List<Place> _places = const [];

  /// The search running: a later one takes its place.
  StreamSubscription<List<Place>>? _running;
  bool _done = true;

  /// [_places] are for what is typed now, not for what was before it.
  bool _current = true;

  /// Enter was pressed before the first result came: it opens when it does.
  bool _openFirst = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_running == null && _last.isNotEmpty) _find(_last);
  }

  @override
  void dispose() {
    _running?.cancel();
    _text.dispose();
    super.dispose();
  }

  void _find(String raw) {
    _last = raw;
    _running?.cancel();
    _done = _current = _openFirst = false;
    _running = PlaceFinder(widget.content, Settings.of(context))
        .find(raw)
        .listen(
          (places) {
            setState(() {
              _places = places;
              _current = true;
            });
            if (_openFirst && places.isNotEmpty) _open(places.first);
          },
          onError: (Object e) => debugPrint('search: $e'),
          onDone: () => setState(() => _done = true),
        );
  }

  /// Opens [place] in the search's stead.
  void _open(Place place) {
    _running?.cancel();
    final navigator = Navigator.of(context);
    FocusScope.of(context).unfocus();
    navigator.pop();
    place.open(navigator.context);
  }

  @override
  Widget build(BuildContext context) {
    final empty = _text.text.trim().isEmpty;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Directionality(
          textDirection: TextDirection.ltr,
          child: TextField(
            key: const ValueKey('jump_search'),
            controller: _text,
            autofocus: true,
            textInputAction: TextInputAction.go,
            decoration: const InputDecoration(
              hintText: '6:1, 6, bukhari 6 or a name',
              prefixIcon: Icon(Icons.search),
              isDense: true,
              border: OutlineInputBorder(),
            ),
            onChanged: (v) => setState(() => _find(v)),
            onSubmitted: (_) {
              if (!_current || _places.isEmpty) {
                _openFirst = !_done;
              } else {
                _open(_places.first);
              }
            },
          ),
        ),
        actions: closeAction(context),
      ),
      body: Directionality(
        textDirection: TextDirection.ltr,
        child: empty
            ? const _Examples()
            : _places.isEmpty
            ? (_done ? const Center(child: Text('Nothing found', key: ValueKey('jump_none'))) : const SizedBox.expand())
            : ListView.separated(
                key: const ValueKey('jump_results'),
                // Clear of the cursor's handle: the field keeps some room for it below itself.
                padding: const EdgeInsets.only(top: 16),
                itemCount: _places.length,
                separatorBuilder: (context, _) =>
                    Divider(height: 1, color: Palette.of(context).ink.withValues(alpha: 0.08)),
                itemBuilder: (context, i) => _PlaceTile(place: _places[i], onTap: () => _open(_places[i])),
              ),
      ),
    );
  }
}

/// What can be typed, while nothing is.
class _Examples extends StatelessWidget {
  const _Examples();

  @override
  Widget build(BuildContext context) => ListView(
    padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
    children: [
      for (final (typed, finds) in const [
        ('6:1', 'a verse'),
        ('6', 'surah 6, page 6, and hadith 6 of every collection'),
        ('p 50', 'a page of the mushaf'),
        ('bukhari 6', 'a hadith of one collection'),
        ('baqarah 255', 'a verse, by the name of its surah'),
        ('yusuf', 'the surahs and books with that name'),
      ])
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SizedBox(
                width: 110,
                child: Text(
                  typed,
                  style: TextStyle(color: Palette.of(context).accent, fontWeight: FontWeight.w600),
                ),
              ),
              Expanded(child: Text(finds)),
            ],
          ),
        ),
    ],
  );
}

class _PlaceTile extends StatelessWidget {
  const _PlaceTile({required this.place, required this.onTap});
  final Place place;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    final size = Settings.of(context);
    final arabic = TextStyle(fontSize: 20 * size.arabicScale, height: 1.7, color: pal.ink);
    return InkWell(
      key: ValueKey('jump_${place.key}'),
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(place.icon, size: 20, color: pal.accent),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text.rich(
                    TextSpan(
                      text: place.title,
                      style: theme.titleSmall,
                      children: [
                        if (place.detail.isNotEmpty)
                          TextSpan(text: '  \u00B7  ${place.detail}', style: theme.bodySmall),
                      ],
                    ),
                  ),
                  if (place.arabic.isNotEmpty)
                    Text.rich(
                      place.arabicFont == 'Hafs'
                          ? hafsSpan(place.arabic, arabic)
                          : TextSpan(
                              text: place.arabic,
                              style: arabic.copyWith(fontFamily: place.arabicFont, letterSpacing: 0),
                            ),
                      textDirection: TextDirection.rtl,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  if (place.english.isNotEmpty)
                    Text(
                      place.english,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: theme.bodyMedium?.copyWith(color: pal.ink.withValues(alpha: 0.75)),
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
