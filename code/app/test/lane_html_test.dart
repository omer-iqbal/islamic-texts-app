import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/lane_html.dart';

/// Lane's text as script 05 v2.0 stores it: every character of the source, with what the reader
/// should not see marked hidden.
void main() {
  const base = TextStyle(fontSize: 15);
  String plain(String html) => laneSpan(html, base).toPlainText();

  test('the bar before a sense marker is stored but not drawn (the user, 2026-12-23)', () {
    const html =
        'it smoked. <span class="bar" hidden>\u2015</span> '
        '<span class="sense" data-type="b" data-n="2">-b2-</span> Also, it steamed.';
    expect(plain(html), 'it smoked.\nb2 Also, it steamed.');
    expect(plain(html), isNot(contains('\u2015')));
  });

  test('a passage of text outside the headword passages is drawn as plain text', () {
    const html = 'Some words about <span class="ar" lang="ar" dir="rtl" data-bw="bxr">\u0628\u062E\u0631</span> first.';
    expect(plain(html), 'Some words about \u0628\u062E\u0631 first.');
  });

  group('drawn from a sense (a reviewed link to sense A2)', () {
    const html =
        'Head. <span class="sense" data-type="A" data-n="1">-A1-</span> first meaning. '
        '<span class="sense" data-type="A" data-n="2">-A2-</span> <i>second</i> meaning.';

    test('from that sense on, after an ellipsis', () {
      expect(laneSpan(html, base, fromSense: 'A2').toPlainText(), '\u2026 A2 second meaning.');
    });

    test('whole when the passage has no such sense, or no sense is asked for', () {
      expect(laneSpan(html, base, fromSense: 'B3').toPlainText(), plain(html));
      expect(plain(html), 'Head.\nA1 first meaning.\nA2 second meaning.');
    });
  });
}
