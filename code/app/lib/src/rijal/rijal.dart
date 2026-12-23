/// The rijal books, narrator biographies (code/docs/rijal-sources.md): rijal.sqlite, which
/// app_bundle.py builds from r03_rijal_db.py's tables. The app copies it out of the APK the first time
/// it is opened, as Content copies its other databases, so the home screen does not wait for it.
library;

import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart' show visibleForTesting;
import 'package:flutter/services.dart' show rootBundle;
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite/sqflite.dart';

/// The Arabic title of each book, for the home screen (the edition's record has the English one).
const rijalTitlesAr = {
  'taqrib-al-tahdhib': '\u062A\u0642\u0631\u064A\u0628 \u0627\u0644\u062A\u0647\u0630\u064A\u0628',
  'al-kashif-al-sitta': '\u0627\u0644\u0643\u0627\u0634\u0641',
};

/// One edition of a rijal book.
class RijalEdition {
  const RijalEdition(this.id, this.book, this.title, this.author, this.editor, this.citeAs);
  final String id, book, title, author, editor;

  /// How to cite a record: `... p. <page>, no. <number>`, or in a book of volumes `... <page>, no. <number>`.
  final String citeAs;

  String get titleAr => rijalTitlesAr[book] ?? title;
}

/// One record of an edition, for the list: an entry, a cross-reference, a heading, the preface or a part of the
/// front matter (an editors' study).
class RijalRow {
  const RijalRow(this.place, this.seq, this.kind, this.number, this.page, this.name);
  final String place, kind;
  final int seq;
  final String? number;

  /// As printed: a page (73), or in a book of volumes volume:page (1:189).
  final String? page;

  /// The name part as printed (names.csv), a heading's words, or the first heading of a part of the front matter;
  /// '' for the preface.
  final String name;

  bool get opens => kind == 'entry' || kind == 'ref' || kind == 'intro' || kind == 'front';
}

/// One record with its text as stored (page markers included).
class RijalEntry {
  const RijalEntry(this.place, this.seq, this.kind, this.number, this.page, this.lastPage, this.note, this.text);
  final String place, kind, text;
  final int seq;
  final String? number, note;

  /// As printed: a page (73), or in a book of volumes volume:page (1:189).
  final String? page, lastPage;
}

/// What the stored note of a record says, for a reader.
String? rijalNote(String? note) => switch (note) {
  null => null,
  'number printed again' => 'The copy prints this number twice; this is the second (listed as a likely misprint).',
  'number without text' => 'The copy has this number but no text.',
  'in brackets' => "The whole entry is in brackets: a reading of Abu al-Ashbal's edition.",
  'inside a line' => 'The copy runs this entry on in the line of the entry before; it starts here, at its number.',
  'page out of order' => 'The copy marks a page here out of its order; the citation leaves it out.',
  _ when note.startsWith('from shamela4-') => _fromShamela(note),
  _ when note.startsWith('filled from ') => _filled(note.substring('filled from '.length)),
  _ => note,
};

/// "openiti-JK000121: pp. 73-74 and the start of p. 75" said for a reader.
String _filled(String rest) {
  final colon = rest.indexOf(': ');
  final copy = colon < 0 ? rest : rest.substring(0, colon);
  final what = colon < 0 ? 'part of this text' : rest.substring(colon + 2).replaceAll('-', '\u2013');
  final name = copy.startsWith('openiti-') ? "OpenITI's ${copy.substring(8)}" : copy;
  return 'Not in the base copy, and taken from another typing of the same print ($name): $what. '
      'It has no vowel marks.';
}

/// A record's text as the reader sees it. Only markup goes, which a part taken from an OpenITI typing
/// carries (the stored text keeps it): a line OpenITI wraps ("~~") joins the line before; paragraph
/// and heading signs ("# ", "### | "), milestones ("ms12") and the typist's bars (" | ") are taken out.
String rijalShown(String text) => text
    .replaceAll(RegExp(r'\n~~'), ' ')
    .replaceAll(RegExp(r' ?\bms\d+\b'), '')
    .replaceAllMapped(RegExp(r'^(<page n="[^"<>]*"/>)?#+ (\|+ ?)?', multiLine: true), (m) => m[1] ?? '')
    .replaceAll(RegExp(r' \|(?= |$)', multiLine: true), '');

/// A record's pages for a reader: p. 73, pp. 73–76; in a book of volumes 1:189, 1:189–190, 1:697–2:5.
String rijalPages(String? page, [String? last]) {
  if (page == null) return 'p. ?';
  final range = last != null && last != page;
  if (!page.contains(':')) return range ? 'pp. $page\u2013$last' : 'p. $page';
  if (!range) return page;
  final (from, to) = (page.split(':'), last.split(':'));
  return from.length == 2 && to.length == 2 && from[0] == to[0] ? '$page\u2013${to[1]}' : '$page\u2013$last';
}

/// What a note `from shamela4-<book>: <what>` says: a part the base copy lacks, from Shamela's copy.
String _fromShamela(String note) {
  final m = RegExp(r'^from shamela4-(\d+): (.+)$').firstMatch(note);
  return m == null
      ? note
      : "Not in the base copy: ${m[2]}, taken as it is from Shamela's copy of the same print (book ${m[1]}). "
            'It has no vowel marks.';
}

/// The words of the first heading of a part of the front matter (Shamela's title tag); '' if it has none.
String rijalFrontTitle(String text) {
  final m = RegExp(r"""<span data-type=['"]title['"][^<>]*>(.*?)</span>""", dotAll: true).firstMatch(text);
  return m == null ? '' : m[1]!.replaceAll(RegExp('<[^<>]*>'), ' ').replaceAll(RegExp(r'\s+'), ' ').trim();
}

/// The citation of a record: the edition's form with its pages and number filled in.
String rijalCitation(RijalEdition e, RijalEntry r) {
  var s = e.citeAs.replaceAll(RegExp(r'(p\. )?<page>'), rijalPages(r.page, r.lastPage));
  s = r.number == null ? s.replaceAll(', no. <number>', '') : s.replaceAll('<number>', r.number!);
  return '$s.';
}

/// The letters of Arabic text for matching, as names.csv's `match` (letters(), hadith_sources_check.py):
/// hamza seats and alif forms to their letter, no hamza on the line, marks, tatweel, spaces or
/// anything that is not a letter.
String rijalMatch(String s) {
  final out = StringBuffer();
  for (final c in s.runes) {
    final l = switch (c) {
      0x0622 || 0x0623 || 0x0625 || 0x0671 => 0x0627,
      0x0624 => 0x0648,
      0x0626 || 0x0649 => 0x064A,
      _ => c,
    };
    if (l >= 0x0622 && l <= 0x064A && l != 0x0640) out.writeCharCode(l);
  }
  return out.toString();
}

final _ibn = '\u0628\u0646';

/// The forms a search looks for: the letters typed, and with every word "bin" written "ibn" as
/// the Taqrib's copy writes it.
List<String> rijalSearchForms(String query) {
  final words = query.trim().split(RegExp(r'\s+'));
  final a = rijalMatch(query);
  final b = rijalMatch(words.map((w) => rijalMatch(w) == _ibn ? '\u0627$_ibn' : w).join(' '));
  return [if (a.isNotEmpty) a, if (b.isNotEmpty && b != a) b];
}

class Rijal {
  Rijal(this.db);
  final Database db;

  static Future<Rijal?>? _opened;

  /// This build's rijal.sqlite, or null when it has none.
  static Future<Rijal?> open() => _opened ??= _open();

  @visibleForTesting
  static set debugOpened(Future<Rijal?>? f) => _opened = f;

  static Future<Rijal?> _open() async {
    final manifest = jsonDecode(await rootBundle.loadString('assets/bundle.json')) as Map<String, dynamic>;
    final hash = (manifest['outputs'] as Map?)?['rijal.sqlite'] as String?;
    if (hash == null) return null;
    final prefs = await SharedPreferences.getInstance();
    final dir = await getDatabasesPath();
    final path = p.join(dir, 'rijal.sqlite');
    if (prefs.getString('copied:rijal.sqlite') != hash || !File(path).existsSync()) {
      await Directory(dir).create(recursive: true);
      final data = await rootBundle.load('assets/rijal.sqlite');
      final tmp = File('$path.tmp');
      await tmp.writeAsBytes(data.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes), flush: true);
      await tmp.rename(path);
      await prefs.setString('copied:rijal.sqlite', hash);
    }
    return Rijal(await openDatabase(path, readOnly: true, singleInstance: true));
  }

  Future<List<RijalEdition>> editions() async => [
    for (final r in await db.rawQuery(
      'SELECT edition_id, book, title, author, editor, cite_as FROM rijal_edition ORDER BY edition_id',
    ))
      RijalEdition(
        r['edition_id'] as String,
        r['book'] as String,
        r['title'] as String,
        r['author'] as String,
        r['editor'] as String,
        r['cite_as'] as String,
      ),
  ];

  /// Every record of an edition in reading order, each with its name as printed.
  Future<List<RijalRow>> rows(String edition) async {
    final names = <String, String>{};
    for (final r in await db.rawQuery(
      "SELECT place, text FROM rijal_name WHERE edition_id = ? AND kind = 'name' ORDER BY place, n",
      [edition],
    )) {
      names.putIfAbsent(r['place'] as String, () => r['text'] as String);
    }
    return [
      for (final r in await db.rawQuery(
        "SELECT place, seq, kind, number, page, CASE WHEN kind IN ('head', 'front') THEN text END head "
        'FROM rijal_entry WHERE edition_id = ? ORDER BY seq',
        [edition],
      ))
        RijalRow(
          r['place'] as String,
          r['seq'] as int,
          r['kind'] as String,
          r['number'] as String?,
          r['page'] as String?,
          switch (r['kind']) {
            'head' => _words(r['head'] as String),
            'front' => rijalFrontTitle(r['head'] as String),
            _ => names[r['place']] ?? '',
          },
        ),
    ];
  }

  /// The places whose name (any form of it: the heading's, another the entry gives, a
  /// cross-reference's) holds the letters searched for.
  Future<Set<String>> search(String edition, String query) async {
    final forms = rijalSearchForms(query);
    if (forms.isEmpty) return {};
    return {
      for (final r in await db.rawQuery(
        "SELECT DISTINCT place FROM rijal_name WHERE edition_id = ? AND kind = 'name' AND "
        '(${forms.map((_) => 'match LIKE ?').join(' OR ')})',
        [edition, for (final f in forms) '%$f%'],
      ))
        r['place'] as String,
    };
  }

  Future<RijalEntry?> entry(String edition, String place) async =>
      _one(await db.rawQuery('$_select WHERE edition_id = ? AND place = ?', [edition, place]));

  /// The entry or cross-reference before ([step] -1) or after (1) [seq]; null at either end. With [front], the
  /// part of the front matter or the preface before or after instead.
  Future<RijalEntry?> step(String edition, int seq, int step, {bool front = false}) async => _one(
    await db.rawQuery(
      "$_select WHERE edition_id = ? AND kind IN (${front ? "'front', 'intro'" : "'entry', 'ref'"}) "
      "AND seq ${step < 0 ? '<' : '>'} ? "
      'ORDER BY seq ${step < 0 ? 'DESC' : 'ASC'} LIMIT 1',
      [edition, seq],
    ),
  );

  static const _select = 'SELECT place, seq, kind, number, page, last_page, note, text FROM rijal_entry';

  static RijalEntry? _one(List<Map<String, Object?>> rs) => rs.isEmpty
      ? null
      : RijalEntry(
          rs.first['place'] as String,
          rs.first['seq'] as int,
          rs.first['kind'] as String,
          rs.first['number'] as String?,
          rs.first['page'] as String?,
          rs.first['last_page'] as String?,
          rs.first['note'] as String?,
          rs.first['text'] as String,
        );

  /// A heading's words: its tags and page markers left out.
  static String _words(String text) => text.replaceAll(RegExp('<[^<>]*>'), ' ').replaceAll(RegExp(r'\s+'), ' ').trim();
}
