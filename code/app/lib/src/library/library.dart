/// The Library by categories (the user, 2026-12-24): after the Quran, the home screen has a tile for each
/// category of books, named by its scholarly term, and the category lists its books. A tafsir opens
/// its author's introduction and the surahs (tafsir_book.dart), a hadith commentary its front matter
/// and the books it comments on (sharh_book.dart), a hadith collection its books and a rijal book its
/// entries, as before.
library;

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../content.dart';
import '../hadith.dart';
import '../rijal/rijal.dart';
import '../rijal/rijal_screens.dart';
import '../settings.dart';
import '../tafsir.dart';
import 'sharh_book.dart';
import 'tafsir_book.dart';
import 'titles.dart';

/// A category of books, by its Arabic term and the same term in Latin letters (both kept here for the
/// Arabic interface to come).
enum BookCategory {
  tafasir('\u0627\u0644\u062A\u0641\u0627\u0633\u064A\u0631', 'Tafasir'),
  hadith('\u0627\u0644\u062D\u062F\u064A\u062B', 'Hadith'),
  shuruh('\u0634\u0631\u0648\u062D \u0627\u0644\u062D\u062F\u064A\u062B', 'Shuruh al-Hadith'),
  rijal('\u0639\u0644\u0645 \u0627\u0644\u0631\u062C\u0627\u0644', "'Ilm al-Rijal");

  const BookCategory(this.ar, this.en);
  final String ar, en;

  /// Whether this build has books of the category.
  bool inBuild(Content c) => switch (this) {
    tafasir => c.files.contains('tafsir.sqlite'),
    hadith => c.collections.isNotEmpty,
    shuruh => c.files.contains('commentary.sqlite'),
    rijal => c.files.contains('rijal.sqlite'),
  };
}

/// A book as a category lists it: its Arabic title, what is said under it, and the screen it opens.
typedef LibraryBook = ({String key, String ar, String title, String by, WidgetBuilder screen});

/// The books of [category] in this build: the tafsirs by their authors' death, the hadith commentaries by the
/// collection they comment on, then by their authors' death.
Future<List<LibraryBook>> libraryBooks(Content content, BookCategory category) async {
  switch (category) {
    case BookCategory.tafasir:
      final db = await content.tafsir();
      if (db == null) return const [];
      return [
        for (final e in await tafsirEditions(db))
          (
            key: 'book_${e.id}',
            ar: bookTitlesAr[e.work] ?? '',
            title: e.title,
            by: e.died.isEmpty ? e.author : '${e.author} (d. ${e.died})',
            screen: (_) => TafsirBookScreen(content: content, db: db, edition: e),
          ),
      ];
    case BookCategory.hadith:
      return [
        for (final c in content.collections)
          (
            key: 'home_${c.id}',
            ar: c.nameAr,
            title: c.nameEn,
            by: '',
            screen: (_) => CollectionScreen(content: content, collection: c),
          ),
      ];
    case BookCategory.shuruh:
      final db = await content.commentary();
      if (db == null) return const [];
      final order = [for (final c in content.collections) c.id];
      int rank(SharhEdition e) => order.contains(e.collection) ? order.indexOf(e.collection) : order.length;
      final editions = await sharhEditions(db);
      editions.sort((a, b) => rank(a) != rank(b) ? rank(a) - rank(b) : a.diedAh - b.diedAh);
      return [
        for (final e in editions)
          (
            key: 'book_${e.id}',
            ar: bookTitlesAr[e.work] ?? '',
            title: e.title,
            by: e.author,
            screen: (_) => SharhBookScreen(content: content, db: db, edition: e),
          ),
      ];
    case BookCategory.rijal:
      final rijal = await Rijal.open();
      if (rijal == null) return const [];
      return [
        for (final e in await rijal.editions())
          (
            key: 'home_rijal_${e.book}',
            ar: e.titleAr,
            title: e.title,
            by: e.editor.isEmpty ? e.author : '${e.author}, ed. ${e.editor}',
            screen: (_) => RijalBookScreen(rijal: rijal, edition: e),
          ),
      ];
  }
}

/// The books of one category.
class CategoryScreen extends StatefulWidget {
  const CategoryScreen({super.key, required this.content, required this.category});
  final Content content;
  final BookCategory category;

  @override
  State<CategoryScreen> createState() => _CategoryScreenState();
}

class _CategoryScreenState extends State<CategoryScreen> {
  // The first time, this copies the category's database out of the APK (a few seconds).
  late final Future<List<LibraryBook>> _books = libraryBooks(widget.content, widget.category);

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      automaticallyImplyLeading: false,
      title: Text(widget.category.en, textDirection: TextDirection.ltr),
      actions: closeAction(context),
    ),
    body: FutureBuilder<List<LibraryBook>>(
      future: _books,
      builder: (context, snap) {
        if (snap.hasError) {
          return Center(child: Text('Could not open the books:\n${snap.error}', textDirection: TextDirection.ltr));
        }
        final books = snap.data;
        if (books == null) return const Center(child: CircularProgressIndicator());
        return ListView(
          key: const ValueKey('category_books'),
          padding: const EdgeInsets.symmetric(vertical: 8),
          children: [for (final b in books) BookTile(book: b)],
        );
      },
    ),
  );
}

/// A book in a category's list.
class BookTile extends StatelessWidget {
  const BookTile({super.key, required this.book});
  final LibraryBook book;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    return Card(
      key: ValueKey(book.key),
      elevation: 0,
      color: pal.accent.withValues(alpha: 0.06),
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: () => Navigator.of(context).push(SlideFromRight(book.screen)),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (book.ar.isNotEmpty)
                Text.rich(
                  libraryArabic(
                    book.ar,
                    TextStyle(fontSize: 24 * Settings.of(context).arabicScale, height: 1.6, color: pal.ink),
                  ),
                  textDirection: TextDirection.rtl,
                ),
              Text(book.title, textDirection: TextDirection.ltr, textAlign: TextAlign.left, style: theme.bodyMedium),
              if (book.by.isNotEmpty)
                Text(book.by, textDirection: TextDirection.ltr, textAlign: TextAlign.left, style: theme.bodySmall),
            ],
          ),
        ),
      ),
    );
  }
}
