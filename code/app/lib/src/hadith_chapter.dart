import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'app.dart';
import 'content.dart';
import 'hadith.dart';
import 'pinch.dart';
import 'settings.dart';

/// A chapter's own text: its title and the text the print gives under it.
class HadithChapterText {
  const HadithChapterText(this.titleAr, this.textAr, {this.marginAr = ''});
  final String titleAr, textAr;

  /// A heading the print gives only in its notes, not its text (the OpenITI copy's words; issue 98).
  final String marginAr;

  /// One chapter from the hadith database [h] (hadith_chapter's title_ar, intro_ar and margin_ar).
  static Future<HadithChapterText?> query(DatabaseExecutor h, String collection, int chapterNo) async {
    final r = await h.rawQuery(
      'SELECT title_ar, intro_ar, margin_ar FROM hadith_chapter WHERE collection = ? AND chapter_no = ?',
      [collection, chapterNo],
    );
    if (r.isEmpty) return null;
    return HadithChapterText(
      hidePrintMarks(r.first['title_ar'] as String? ?? ''),
      hidePrintMarks(r.first['intro_ar'] as String? ?? ''),
      marginAr: hidePrintMarks(r.first['margin_ar'] as String? ?? ''),
    );
  }
}

extension HadithChapterContent on Content {
  Future<HadithChapterText?> hadithChapterText(String collection, int chapterNo) async =>
      HadithChapterText.query((await hadith())!, collection, chapterNo);
}

/// The page of a chapter (baab) that has text but no hadith of its own: Malik's own
/// statements, Muslim's introduction, a chapter of verses. Its title, then its text.
class HadithChapterScreen extends StatefulWidget {
  const HadithChapterScreen({super.key, required this.title, required this.load});

  /// The app bar's title: the collection and the chapter's number, if it has one.
  final String title;
  final Future<HadithChapterText?> Function() load;

  @override
  State<HadithChapterScreen> createState() => _HadithChapterScreenState();
}

class _HadithChapterScreenState extends State<HadithChapterScreen> {
  late final Future<HadithChapterText?> _text = widget.load();

  @override
  Widget build(BuildContext context) {
    return PinchTextSize(
      child: Scaffold(
        appBar: AppBar(
          automaticallyImplyLeading: false,
          title: Text(widget.title, textDirection: TextDirection.ltr),
          actions: [textSizeAction(context), ...closeAction(context)],
        ),
        body: FutureBuilder<HadithChapterText?>(
          future: _text,
          builder: (context, snap) {
            if (snap.hasError) {
              return Center(
                child: Text('Could not open the chapter:\n${snap.error}', textDirection: TextDirection.ltr),
              );
            }
            if (snap.connectionState != ConnectionState.done) return const Center(child: CircularProgressIndicator());
            final t = snap.data;
            if (t == null) return const Center(child: Text('This chapter is not in the database.'));
            final pal = Palette.of(context);
            final size = Settings.of(context);
            return ListView(
              key: const ValueKey('hadith_chapter'),
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
              children: [
                if (t.titleAr.isEmpty && t.marginAr.isNotEmpty)
                  Text(
                    "Heading the print gives only in its notes (the OpenITI copy's words):",
                    key: const ValueKey('hadith_chapter_margin_label'),
                    textDirection: TextDirection.ltr,
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(color: pal.accent),
                  ),
                Text.rich(
                  hafsSpan(
                    t.titleAr.isNotEmpty
                        ? t.titleAr
                        : t.marginAr.isNotEmpty
                        ? t.marginAr
                        : '\u0628\u0627\u0628',
                    TextStyle(
                      fontSize: size.arabicSize * 0.75,
                      height: 1.6,
                      color: t.titleAr.isEmpty && t.marginAr.isNotEmpty ? pal.ink.withValues(alpha: 0.55) : pal.accent,
                    ),
                  ),
                  key: const ValueKey('hadith_chapter_title'),
                ),
                const Divider(height: 20),
                Text.rich(
                  hafsSpan(t.textAr, TextStyle(fontSize: size.arabicSize * 0.8, height: 1.8, color: pal.ink)),
                  key: const ValueKey('hadith_chapter_text'),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}
