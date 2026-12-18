/// Note markers in the editor (design: code/docs/reviewed-edits.md, "Editor"): each
/// `[^N]` is one placeholder character, drawn as a raised number. It moves and is
/// deleted as one, and its brackets cannot flip in right-to-left text. On save the
/// placeholders go back to `[^N]`, in order.
library;

import 'package:material_ui/material_ui.dart';

/// The object replacement character: what a WidgetSpan stands for in an editable text.
const String markerPlaceholder = '￼';
final RegExp notePattern = RegExp(r'\[\^([^\]\s]+)\]');

/// [text] with each marker replaced by the placeholder, and the markers' labels in order.
(String, List<String>) hideMarkers(String text) {
  final labels = <String>[];
  final shown = text.replaceAllMapped(notePattern, (m) {
    labels.add(m[1]!);
    return markerPlaceholder;
  });
  return (shown, labels);
}

/// The inverse of [hideMarkers].
String showMarkers(String shown, List<String> labels) {
  var i = 0;
  return shown.replaceAllMapped(markerPlaceholder, (_) => '[^${labels[i++]}]');
}

/// A text controller that shows each marker as a raised label. A deleted
/// placeholder takes its marker with it; a typed or pasted one is dropped,
/// so markers can be removed in the editor but not made.
class MarkerController extends TextEditingController {
  MarkerController._(String shown, this._labels) : super(text: shown);

  factory MarkerController.of(String text, {bool numbered = false}) {
    final (shown, labels) = hideMarkers(text);
    return MarkerController._(shown, labels).._numbered = numbered;
  }

  List<String> _labels;

  /// Draw the markers 1, 2, 3 in order, whatever their labels (the reader's own text,
  /// renumbered on save).
  bool _numbered = false;

  /// Puts a new marker [label] at the cursor (at the end, if there is none).
  void insertMarker(String label) {
    final sel = selection;
    final at = sel.isValid ? sel.end : text.length;
    final before = markerPlaceholder.allMatches(text.substring(0, at)).length;
    _labels = [..._labels]..insert(before, label);
    super.value = TextEditingValue(
      text: text.substring(0, at) + markerPlaceholder + text.substring(at),
      selection: TextSelection.collapsed(offset: at + 1),
    );
  }

  /// The markers left, in order.
  List<String> get labels => List.unmodifiable(_labels);

  /// The text with its markers written out again: what is saved.
  String get markedText => showMarkers(text, _labels);

  @override
  set value(TextEditingValue next) {
    final old = text, now = next.text;
    if (old == now) {
      super.value = next;
      return;
    }
    var pre = 0;
    while (pre < old.length && pre < now.length && old[pre] == now[pre]) {
      pre++;
    }
    var suf = 0;
    while (suf < old.length - pre && suf < now.length - pre && old[old.length - 1 - suf] == now[now.length - 1 - suf]) {
      suf++;
    }
    final before = markerPlaceholder.allMatches(old.substring(0, pre)).length;
    final removed = markerPlaceholder.allMatches(old.substring(pre, old.length - suf)).length;
    final inserted = now.substring(pre, now.length - suf);
    final labels = [..._labels]..removeRange(before, before + removed);
    if (!inserted.contains(markerPlaceholder)) {
      _labels = labels;
      super.value = next;
      return;
    }
    final clean = inserted.replaceAll(markerPlaceholder, '');
    int shift(int offset) {
      if (offset <= pre) return offset;
      final upTo = (offset - pre).clamp(0, inserted.length);
      return offset - markerPlaceholder.allMatches(inserted.substring(0, upTo)).length;
    }

    _labels = labels;
    final sel = next.selection;
    super.value = TextEditingValue(
      text: now.substring(0, pre) + clean + now.substring(now.length - suf),
      selection: sel.isValid
          ? sel.copyWith(baseOffset: shift(sel.baseOffset), extentOffset: shift(sel.extentOffset))
          : sel,
    );
  }

  @override
  TextSpan buildTextSpan({required BuildContext context, TextStyle? style, required bool withComposing}) {
    final s = style ?? const TextStyle();
    final mark = s.copyWith(
      fontSize: (s.fontSize ?? 14) * 0.65,
      color: Theme.of(context).colorScheme.primary,
      fontWeight: FontWeight.w600,
    );
    final children = <InlineSpan>[];
    var i = 0, start = 0;
    for (var k = 0; k < text.length; k++) {
      if (text[k] != markerPlaceholder) continue;
      if (k > start) children.add(TextSpan(text: text.substring(start, k)));
      children.add(
        WidgetSpan(
          alignment: PlaceholderAlignment.top,
          child: Text(_numbered ? '${++i}' : _labels[i++], style: mark, textDirection: TextDirection.ltr),
        ),
      );
      start = k + 1;
    }
    if (start < text.length) children.add(TextSpan(text: text.substring(start)));
    return TextSpan(style: style, children: children);
  }
}
