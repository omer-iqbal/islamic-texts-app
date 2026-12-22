import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/content.dart';

/// h02 1.12 gives a narrator's name the source 'narrator 1.0': the Word screen says why it has no
/// Lane link (the user, 2026-12-23).
void main() {
  test("a narrator's name says it has no Lane link, and why", () {
    final note = Content.hadithSourceNote('narrator 1.0');
    expect(note, contains('chain of narrators'));
    expect(note, contains('no Lane link'));
    expect(note, isNot(contains('Machine analysed')));
  });
}
