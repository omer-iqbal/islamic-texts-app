import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/edits/markers.dart';

void main() {
  test('markers out and back in, in order', () {
    const t = 'One[^1] two.[^25a] three[^2122-A]';
    final (shown, labels) = hideMarkers(t);
    expect(shown, 'One￼ two.￼ three￼');
    expect(labels, ['1', '25a', '2122-A']);
    expect(showMarkers(shown, labels), t);
  });

  test('typing around a marker keeps it; deleting its placeholder removes it', () {
    final c = MarkerController.of('One[^1] two[^2] three[^3].');
    c.value = c.value.copyWith(text: 'One￼ two!￼ three￼.');
    expect(c.markedText, 'One[^1] two![^2] three[^3].');
    c.value = c.value.copyWith(text: 'One￼ two! three￼.');
    expect(c.labels, ['1', '3']);
    expect(c.markedText, 'One[^1] two! three[^3].');
    c.value = c.value.copyWith(text: 'One three￼.');
    expect(c.markedText, 'One three[^3].');
  });

  test('a pasted or typed placeholder is dropped, and the cursor follows', () {
    final c = MarkerController.of('One[^1] two.');
    c.value = const TextEditingValue(text: 'One￼ t￼X￼wo.', selection: TextSelection.collapsed(offset: 9));
    expect(c.text, 'One￼ tXwo.');
    expect(c.selection.baseOffset, 7);
    expect(c.markedText, 'One[^1] tXwo.');
  });

  testWidgets('a marker is drawn as its raised label inside the field', (tester) async {
    final c = MarkerController.of('Praise[^5] be to God.');
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(body: TextField(controller: c, maxLines: null)),
      ),
    );
    expect(find.text('5'), findsOneWidget);
    await tester.enterText(find.byType(TextField), 'Praise￼ be to Allah.');
    await tester.pump();
    expect(c.markedText, 'Praise[^5] be to Allah.');
    expect(find.text('5'), findsOneWidget);
  });
}
