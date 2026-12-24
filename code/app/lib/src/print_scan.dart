/// "Open the print": the scan of a printed page on archive.org, opened in the browser
/// (code/docs/print-scans-plan.md and print-scans-method.md). The pipeline's scan_db.py ships
/// print_scan (where each print's volumes are scanned, and how far the scan's page numbers are from the
/// printed ones) in hadith.sqlite and commentary.sqlite, and print_scan_page (the page each hadith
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

/// The scan of printed page [page] of volume [vol] of a print (a commentary's edition_id or a hadith
/// collection), or null when the print has none for that page.
Future<PrintScan?> printScan(Database db, String printId, int vol, int page) async {
  if (!await _hasTable(db, 'print_scan')) return null;
  final r = await db.rawQuery(
    'SELECT item, file, gap, reprint, earlier_printing FROM print_scan '
    'WHERE print_id = ? AND vol = ? AND first_page <= ? AND last_page >= ?',
    [printId, vol, page, page],
  );
  if (r.isEmpty) return null;
  return PrintScan(
    vol: vol,
    page: page,
    item: r.first['item'] as String,
    file: r.first['file'] as String,
    gap: r.first['gap'] as int,
    reprint: r.first['reprint'] as String,
    earlier: r.first['earlier_printing'] as String,
  );
}

/// The scan of the page a commentary record starts on ('V:P'), or null.
Future<PrintScan?> recordScan(Database db, String editionId, String? firstPage) async {
  final i = firstPage?.indexOf(':') ?? -1;
  if (i < 0) return null;
  final vol = int.tryParse(firstPage!.substring(0, i)), page = int.tryParse(firstPage.substring(i + 1));
  if (vol == null || page == null) return null;
  return printScan(db, editionId, vol, page);
}

/// The scan of the page a hadith starts on: its page as the scan shows it (print_scan_page), else our
/// page data. A hadith left out of print_scan_page while the table is there gets none (its page is out
/// of the book's order: scan_hadith.py).
Future<PrintScan?> hadithScan(Database hadith, String key) async {
  final collection = key.substring(0, key.indexOf(':'));
  Map<String, Object?>? at;
  if (await _hasTable(hadith, 'print_scan_page')) {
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
        onPressed: () async {
          final messenger = ScaffoldMessenger.maybeOf(context);
          if (!await openInBrowser(s.uri)) {
            messenger?.showSnackBar(const SnackBar(content: Text('The browser could not be opened.')));
          }
        },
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
