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
  'tahdhib-al-kamal': '\u062A\u0647\u0630\u064A\u0628 \u0627\u0644\u0643\u0645\u0627\u0644',
  'tahdhib-al-tahdhib': '\u062A\u0647\u0630\u064A\u0628 \u0627\u0644\u062A\u0647\u0630\u064A\u0628',
};

/// One edition of a rijal book.
class RijalEdition {
  const RijalEdition(this.id, this.book, this.title, this.author, this.editor, this.citeAs);
  final String id, book, title, author, editor;

  /// How to cite a record: `... p. <page>, no. <number>`, or in a book of volumes `... <page>, no. <number>`.
  final String citeAs;

  String get titleAr => rijalTitlesAr[book] ?? title;
}

/// One record of an edition, for the list: an entry (numbered or not), a cross-reference, a heading, the preface
/// or a part of the front matter (an editors' study, a volume's opening).
class RijalRow {
  const RijalRow(this.place, this.seq, this.kind, this.number, this.page, this.name, {this.note, this.more = false});
  final String place, kind;
  final int seq;
  final String? number;

  /// The stored note (entries.csv): where the number or key differs from the print, among others.
  final String? note;

  /// As printed: a page (73), or in a book of volumes volume:page (1:189).
  final String? page;

  /// The name part as printed (names.csv), a heading's words, or the first heading of a part of the front matter;
  /// '' for the preface.
  final String name;

  /// A heading whose record holds text after the heading (the author's words on the chapter): it opens.
  final bool more;

  bool get opens =>
      kind == 'entry' || kind == 'unnumbered' || kind == 'ref' || kind == 'intro' || kind == 'front' || more;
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

/// A stored note's parts: r09 joins several with '; ' (a part may itself hold '; ').
List<String> rijalNoteParts(String? note) => note == null || note.isEmpty
    ? const []
    : note.split(RegExp('; (?=number |second run |inside a line|the print gives )'));

/// How an entry is numbered on screen: its number, or where the print gives that number to more than one
/// entry, its key's place (3400-2), so that the two are told apart (the user, 2026-12-23).
String rijalNo(String place, String? number) => number == null ? '' : (place.startsWith('$number-') ? place : number);

/// How a record is named on screen by its number: No. 13 (No. 3400-2 for a number given twice). In a book that
/// numbers each volume again, whose places start with the volume (the user, 2026-12-24), Vol. 6, no. 13; an entry
/// the print leaves unnumbered, Vol. 10, after no. 127; a volume's opening, Vol. 2, opening (v2:front, or vol:2 as
/// Tahdhib al-Kamal keys it). '' for any other record.
String rijalLabel(String place, String? number) {
  final opening = RegExp(r'^vol:(\d+)$').firstMatch(place);
  if (opening != null) return 'Vol. ${opening[1]}, opening';
  final v = RegExp(r'^v(\d+):(.+)$').firstMatch(place);
  if (v == null) return number == null ? '' : 'No. ${rijalNo(place, number)}';
  final (vol, rest) = (v[1]!, v[2]!);
  if (rest == 'front') return 'Vol. $vol, opening';
  final after = RegExp(r'^(?:(.+):)?after(?:-(\d+))?$').firstMatch(rest);
  if (after != null) {
    final which = after[2] == null ? '' : ' (${after[2]})';
    return after[1] == null ? 'Vol. $vol, before no. 1$which' : 'Vol. $vol, after no. ${after[1]}$which';
  }
  return number == null ? '' : 'Vol. $vol, no. ${rijalNo(rest, number)}';
}

/// A place in a note: as the label says it where the place starts with the volume, else as it is.
String _as(String? place, String? number) {
  if (place == null) return '?';
  final label = rijalLabel(place, number);
  return place.startsWith(RegExp(r'v\d+:')) && label.isNotEmpty ? label : place;
}

/// Short words for the list where an entry's number or key differs from the print (the user, 2026-12-23: show
/// every correction): corrected, second run, used again, number added, unnumbered.
List<String> rijalTags(String? note) => [
  for (final n in rijalNoteParts(note))
    if (n.startsWith('number corrected'))
      'corrected'
    else if (n.startsWith('second run'))
      'second run'
    else if (n == 'number used again in the print')
      'used again'
    else if (n.startsWith('number added'))
      'number added'
    else if (n == 'the print gives no number')
      'unnumbered',
];

/// The number as the print has it, for the citation: a misprint of the print is cited as printed, and a number
/// added where the print has none is not cited.
String? rijalPrinted(String? number, String? note) {
  for (final n in rijalNoteParts(note)) {
    final m = RegExp(r'^number corrected: the print has (\d+), a misprint$').firstMatch(n);
    if (m != null) return m[1];
    if (n == _addedNone) return null;
  }
  return number;
}

const _addedNone = 'number added: the print and the copy give this entry none';

/// What the stored note of a record says, for a reader; [place] and [number] fill in what a note about the
/// number leaves out.
String? rijalNote(String? note, {String? place, String? number}) {
  final parts = rijalNoteParts(note);
  if (parts.isEmpty) return null;
  return parts.map((n) => _note(n, place, number)).join(' ');
}

String _note(String note, String? place, String? number) {
  var m = RegExp(r'^number corrected: the copy types (.+); the print has (\d+)$').firstMatch(note);
  if (m != null) {
    return 'Number corrected: the copy types ${m[1]}; the print has ${m[2]} (checked in a scan of the print), '
        'and the entry is listed under it.';
  }
  m = RegExp(r'^number corrected: the print has (\d+), a misprint$').firstMatch(note);
  if (m != null) {
    return 'Number corrected: the print numbers this entry ${m[1]}, a misprint (checked in a scan of the print). '
        'It is listed here as ${number ?? '?'}, the number between the entries before and after it.';
  }
  m = RegExp(r"^number corrected: the copy types (\d+); the scan's last digit is unclear \((\d+) or (\d+)\)$")
      .firstMatch(note);
  if (m != null) {
    return 'Number corrected: the copy types ${m[1]}; in the scan of the print the last digit is unclear '
        '(${m[2]} or ${m[3]}). It is listed as ${number ?? '?'}, the number between the entries before and after it.';
  }
  m = RegExp(r'^second run of (\d+)-(\d+) in the print$').firstMatch(note);
  if (m != null) {
    return 'The print numbers ${m[1]}\u2013${m[2]} twice: after ${m[2]} it starts again at ${m[1]}. This entry is '
        'in the second run: the print has ${number ?? '?'}, listed here as ${_as(place, number)}.';
  }
  m = RegExp(r'^number (\d+) printed beside the last line: no entry has it$').firstMatch(note);
  if (m != null) {
    return "The print also sets the number ${m[1]} beside this entry's last line (checked in a scan of the print). "
        'No entry starts there, so none is listed as ${m[1]}.';
  }
  m = RegExp(r'^number corrected: the print sets (\d+) a line high; the copy gives this entry (\d+|none)$')
      .firstMatch(note);
  if (m != null) {
    return 'Number corrected: the copy gives this entry ${m[2] == 'none' ? 'no number' : m[2]}; the print sets ${m[1]} '
        'a line too high, beside the line above (checked in a scan of the print). It is listed here as ${m[1]}.';
  }
  m = RegExp(r"^number (\d+) typed in the last line: it is the next entry's$").firstMatch(note);
  if (m != null) {
    return "The number ${m[1]} in this entry's last line is the next entry's: the print sets it a line too high "
        '(checked in a scan of the print).';
  }
  if (note == 'number used again in the print') {
    return 'The print gives the number ${number ?? '?'} to more than one entry; this one is listed here as '
        '${_as(place, number)}.';
  }
  if (note == 'number added from the print: the copy gives none') {
    return 'Number added: the copy gives this entry no number; the print has ${number ?? '?'} (checked in a scan of '
        'the print).';
  }
  if (note == _addedNone) {
    return 'Number added: neither the print nor the copy numbers this entry (checked in a scan of the print). It is '
        'listed as ${number ?? '?'}, the number left for it between the entries before and after it; the citation '
        'gives no number.';
  }
  if (note == 'the print gives no number') {
    return 'The print gives this entry no number (checked in a scan of the print), and no number is missing around '
        'it. It is listed after the entry before it${place == null ? '' : ', as ${_as(place, number)}'}.';
  }
  return _said(note);
}

String _said(String note) => switch (note) {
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
/// A heading tag the copy never closes (once, Tahdhib al-Tahdhib 8:807, an entry all on one line) ends after
/// the entry's number and bracketed name, or else with its line, so that the text is not drawn as its heading.
String rijalShown(String text) => _closeTitle(
  text
      .replaceAll(RegExp(r'\n~~'), ' ')
      .replaceAll(RegExp(r' ?\bms\d+\b'), '')
      .replaceAllMapped(RegExp(r'^(<page n="[^"<>]*"/>)?#+ (\|+ ?)?', multiLine: true), (m) => m[1] ?? '')
      .replaceAll(RegExp(r' \|(?= |$)', multiLine: true), ''),
);

String _closeTitle(String text) {
  final open = RegExp(r"""<span data-type=['"]title['"][^<>]*>""").allMatches(text).lastOrNull;
  if (open == null || text.contains('</span>', open.end)) return text;
  final brackets = RegExp(r'\s*\([^()\n]*\)\s*\([^()\n]*\)').matchAsPrefix(text, open.end);
  final end = brackets?.end ?? text.indexOf('\n', open.end);
  return end < 0 ? '$text</span>' : '${text.substring(0, end)}</span>${text.substring(end)}';
}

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

/// A record's pages one by one, for its editor's notes: 6:287 to 6:289 is 6:287, 6:288, 6:289; across two
/// volumes, the first and the last; at most 40.
List<String> rijalPageList(String? page, [String? last]) {
  if (page == null) return const [];
  if (last == null || last == page) return [page];
  final (a, b) = (page.split(':'), last.split(':'));
  if (a.length == 2 && b.length == 2 && a[0] == b[0]) {
    final (from, to) = (int.tryParse(a[1]), int.tryParse(b[1]));
    if (from != null && to != null && to >= from && to - from < 40) {
      return [for (var p = from; p <= to; p++) '${a[0]}:$p'];
    }
  }
  return [page, last];
}

/// The citation of a record: the edition's form with its pages and number filled in.
String rijalCitation(RijalEdition e, RijalEntry r) {
  var s = e.citeAs.replaceAll(RegExp(r'(p\. )?<page>'), rijalPages(r.page, r.lastPage));
  final printed = rijalPrinted(r.number, r.note);
  s = printed == null ? s.replaceAll(', no. <number>', '') : s.replaceAll('<number>', printed);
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
        "SELECT place, seq, kind, number, page, note, CASE WHEN kind IN ('head', 'front', 'vol') THEN text END head "
        'FROM rijal_entry WHERE edition_id = ? ORDER BY seq',
        [edition],
      ))
        RijalRow(
          r['place'] as String,
          r['seq'] as int,
          _kind(r['kind']),
          r['number'] as String?,
          r['page'] as String?,
          switch (_kind(r['kind'])) {
            'head' => _heading(r['head'] as String).$1,
            'front' => rijalFrontTitle(r['head'] as String),
            _ => names[r['place']] ?? '',
          },
          note: r['note'] as String?,
          more: r['kind'] == 'head' && _heading(r['head'] as String).$2,
        ),
    ];
  }

  /// A heading record's words for the list: its heading tag's, or all of them where it has none; and whether
  /// text follows the heading.
  static (String, bool) _heading(String text) {
    final title = rijalFrontTitle(text);
    if (title.isEmpty) return (_words(text), false);
    final m = RegExp(r"""<span data-type=['"]title['"][^<>]*>.*?</span>""", dotAll: true).firstMatch(text)!;
    return (title, _words(text.substring(m.end)).isNotEmpty);
  }

  /// The modern editor's footnotes printed on [pages] ('V:P'), in their order: (page, text). None where the
  /// edition has none, or the database is from before the table (r03 0.3).
  Future<List<(String, String)>> editorNotes(String edition, List<String> pages) async {
    if (pages.isEmpty) return const [];
    try {
      final rows = await db.rawQuery(
        'SELECT page, text FROM rijal_editor WHERE edition_id = ? AND page IN (${pages.map((_) => '?').join(',')})',
        [edition, ...pages],
      );
      final by = {for (final r in rows) r['page'] as String: r['text'] as String};
      return [
        for (final p in pages)
          if (by[p] != null) (p, by[p]!),
      ];
    } on DatabaseException {
      return const [];
    }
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

  /// The entry (numbered or not) or cross-reference before ([step] -1) or after (1) [seq]; null at either end. With [front], the
  /// part of the front matter or the preface before or after instead.
  Future<RijalEntry?> step(String edition, int seq, int step, {bool front = false}) async => _one(
    await db.rawQuery(
      "$_select WHERE edition_id = ? AND kind IN (${front ? "'front', 'vol', 'intro'" : "'entry', 'unnumbered', 'ref'"}) "
      "AND seq ${step < 0 ? '<' : '>'} ? "
      'ORDER BY seq ${step < 0 ? 'DESC' : 'ASC'} LIMIT 1',
      [edition, seq],
    ),
  );

  static const _select = 'SELECT place, seq, kind, number, page, last_page, note, text FROM rijal_entry';

  /// A record's kind as the screens know it: a volume's opening that Tahdhib al-Kamal keys vol:2 (kind vol) is
  /// front matter, as Tahdhib al-Tahdhib's v2:front is.
  static String _kind(Object? kind) => kind == 'vol' ? 'front' : kind as String;

  static RijalEntry? _one(List<Map<String, Object?>> rs) => rs.isEmpty
      ? null
      : RijalEntry(
          rs.first['place'] as String,
          rs.first['seq'] as int,
          _kind(rs.first['kind']),
          rs.first['number'] as String?,
          rs.first['page'] as String?,
          rs.first['last_page'] as String?,
          rs.first['note'] as String?,
          rs.first['text'] as String,
        );

  /// A heading's words: its tags and page markers left out.
  static String _words(String text) => text.replaceAll(RegExp('<[^<>]*>'), ' ').replaceAll(RegExp(r'\s+'), ' ').trim();
}
