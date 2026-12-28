/// "Open the print": the scan of a printed page on archive.org, opened in the browser
/// (code/docs/print-scans-plan.md and print-scans-method.md). The pipeline's scan_db.py ships
/// print_scan (where each print's volumes are scanned, and how far the scan's page numbers are from the
/// printed ones) in hadith.sqlite, commentary.sqlite and tafsir.sqlite, and print_scan_page (the page each hadith
/// starts on, as the scan shows it) in hadith.sqlite. No address is stored: it is made here.
library;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

/// Where one printed page is scanned.
class PrintScan {
  const PrintScan({
    required this.vol,
    required this.page,
    required this.item,
    required this.file,
    required this.gap,
    this.reprint = '',
    this.earlier = '',
  });
  final int vol, page, gap;

  /// The archive.org item, and the PDF in it (its path without .pdf; empty when the item has one PDF).
  final String item, file;

  /// Which printing the scan is, when it is a later reprint with our print's pages ('4th printing,
  /// 1414 AH / 1994'); empty when it is our own printing.
  final String reprint;

  /// The same when it is an earlier printing that ours was made from ('1st printing, 1347 AH / 1929').
  final String earlier;

  /// What the link adds for a scan that is not our own printing: ' (reprint)'.
  String get printing => reprint.isNotEmpty ? ' (reprint)' : (earlier.isNotEmpty ? ' (earlier printing)' : '');

  /// The line under such a link; empty for our own printing.
  String get printingNote => reprint.isNotEmpty
      ? 'The scan is a later reprint with the same pages: $reprint.'
      : (earlier.isNotEmpty ? 'The scan is an earlier printing with the same pages: $earlier.' : '');

  /// The scan's page number in the viewer, counted from 0.
  int get leaf => page + gap;

  Uri get uri => scanUri(item, file, leaf);

  /// 'vol. 3, p. 214'.
  String get label => 'vol. $vol, p. $page';
}

/// The viewer's address of scan page [leaf]: `https://archive.org/details/<item>/<file>/page/n<leaf>/mode/1up`,
/// without the file when the item has one PDF (with it, such an item opens at its first page). The
/// file keeps its folders; each part is URL-quoted.
Uri scanUri(String item, String file, int leaf) => Uri(
  scheme: 'https',
  host: 'archive.org',
  pathSegments: ['details', item, if (file.isNotEmpty) ...file.split('/'), 'page', 'n$leaf', 'mode', '1up'],
);

Future<bool> _hasTable(Database db, String name) async =>
    (await db.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [name])).isNotEmpty;

/// Where all of one print is scanned (a commentary's or tafsir's edition_id, or a hadith collection):
/// its rows of print_scan, one to a few for each volume, so that every page mark in a text can be
/// looked up without asking the database again.
class PrintScans {
  const PrintScans._(this._rows);
  final List<Map<String, Object?>> _rows;

  /// Empty for a print without scans, and in a build without the table.
  static Future<PrintScans> of(Database db, String printId) async => PrintScans._(
    await _hasTable(db, 'print_scan')
        ? await db.rawQuery(
            'SELECT vol, first_page, last_page, item, file, gap, reprint, earlier_printing FROM print_scan '
            'WHERE print_id = ?',
            [printId],
          )
        : const [],
  );

  /// The scan of printed page [page] of volume [vol], or null when there is none.
  PrintScan? page(int vol, int page) {
    for (final r in _rows) {
      if (r['vol'] == vol && page >= (r['first_page'] as int) && page <= (r['last_page'] as int)) {
        return PrintScan(
          vol: vol,
          page: page,
          item: r['item'] as String,
          file: r['file'] as String,
          gap: r['gap'] as int,
          reprint: r['reprint'] as String,
          earlier: r['earlier_printing'] as String,
        );
      }
    }
    return null;
  }

  /// The scan of a page as the texts mark it ('V:P'), or null.
  PrintScan? at(String? mark) {
    final i = mark?.indexOf(':') ?? -1;
    if (i < 0) return null;
    final vol = int.tryParse(mark!.substring(0, i)), p = int.tryParse(mark.substring(i + 1));
    return vol == null || p == null ? null : page(vol, p);
  }
}

/// The scan of printed page [page] of volume [vol] of a print (a commentary's edition_id or a hadith
/// collection), or null when the print has none for that page.
Future<PrintScan?> printScan(Database db, String printId, int vol, int page) async =>
    (await PrintScans.of(db, printId)).page(vol, page);

/// The scan of the page a commentary record starts on ('V:P'), or null.
Future<PrintScan?> recordScan(Database db, String editionId, String? firstPage) async =>
    (await PrintScans.of(db, editionId)).at(firstPage);

/// The scan of the page a hadith starts on: its page as the scan shows it (print_scan_page), else our
/// page data. A hadith left out of print_scan_page while its collection has pages there gets none (its page
/// is out of the book's order: scan_hadith.py). A collection with no pages there (a copy that marks every
/// page, as Musnad Ahmad's and al-Darimi's) uses our page data, as scan_db.py counts it.
Future<PrintScan?> hadithScan(Database hadith, String key) async {
  final collection = key.substring(0, key.indexOf(':'));
  Map<String, Object?>? at;
  if (await _hasTable(hadith, 'print_scan_page') &&
      (await hadith.rawQuery('SELECT 1 FROM print_scan_page WHERE print_id = ? LIMIT 1', [collection])).isNotEmpty) {
    final r = await hadith.rawQuery('SELECT vol, page FROM print_scan_page WHERE key = ?', [key]);
    if (r.isEmpty) return null;
    at = r.first;
  } else {
    final r = await hadith.rawQuery('SELECT vol, page FROM hadith WHERE key = ?', [key]);
    if (r.isNotEmpty) at = r.first;
  }
  final vol = _int(at?['vol']), page = _int(at?['page']);
  if (vol == null || page == null) return null;
  return printScan(hadith, collection, vol, page);
}

int? _int(Object? v) => v is int ? v : (v is String ? int.tryParse(v) : null);

const _open = MethodChannel('mushaf_study/open');

/// Opens [uri] in the phone's browser (MainActivity's "mushaf_study/open" channel, archive.org only);
/// false if it could not.
Future<bool> openInBrowser(Uri uri) async {
  try {
    return await _open.invokeMethod<bool>('openUrl', uri.toString()) ?? false;
  } on PlatformException {
    return false;
  } on MissingPluginException {
    return false;
  }
}

/// Opens [scan] in the browser, and says so when it could not.
Future<void> openScan(BuildContext context, PrintScan scan) async {
  final messenger = ScaffoldMessenger.maybeOf(context);
  if (!await openInBrowser(scan.uri)) {
    messenger?.showSnackBar(const SnackBar(content: Text('The browser could not be opened.')));
  }
}

/// "Open the print · vol. 3, p. 214": opens the scan in the browser. Nothing when there is no scan. A scan
/// of a later reprint or an earlier printing says so, with a line under the link naming the printing.
class PrintScanLink extends StatefulWidget {
  const PrintScanLink({super.key, required this.scan, this.what = 'Open the print'});
  final Future<PrintScan?> scan;
  final String what;

  @override
  State<PrintScanLink> createState() => _PrintScanLinkState();
}

class _PrintScanLinkState extends State<PrintScanLink> {
  PrintScan? _scan;

  @override
  void initState() {
    super.initState();
    widget.scan.then((s) {
      if (mounted && s != null) setState(() => _scan = s);
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = _scan;
    if (s == null) return const SizedBox.shrink();
    final link = Align(
      alignment: Alignment.centerLeft,
      child: TextButton.icon(
        key: const ValueKey('print_scan_link'),
        style: TextButton.styleFrom(padding: EdgeInsets.zero, visualDensity: VisualDensity.compact),
        onPressed: () => openScan(context, s),
        icon: const Icon(Icons.open_in_new, size: 18),
        label: Text('${widget.what} \u00B7 ${s.label}${s.printing}', textDirection: TextDirection.ltr),
      ),
    );
    if (s.printing.isEmpty) return link;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        link,
        Container(
          alignment: Alignment.centerLeft,
          padding: const EdgeInsets.only(bottom: 12),
          child: Text(
            s.printingNote,
            key: const ValueKey('print_scan_printing'),
            textDirection: TextDirection.ltr,
            style: Theme.of(context).textTheme.bodySmall,
          ),
        ),
      ],
    );
  }
}
