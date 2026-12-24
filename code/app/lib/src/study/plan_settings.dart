/// A plan's own reading settings (design: code/docs/study-module-ideas.md,
/// "Revisions decided 2026-12-13"). Copied from the app's settings when a
/// plan is made and changed only in the plan, so that changing the app's
/// settings, or another plan's, never changes how a plan reads.
library;

import 'dart:convert';

import '../notes/editions.dart';

/// What a plan logs or rates as one unit.
enum StudyUnit {
  /// The day's passage, as cut by the plan (plans made before 2026-12-13).
  passage,
  page,
  ruku,
  ayah;

  static StudyUnit parse(String? name) => values.firstWhere((u) => u.name == name, orElse: () => passage);
}

class PlanSettings {
  const PlanSettings({
    this.mushaf = 'madinah',
    this.view = 'page',
    this.translations = const [],
    this.unit = StudyUnit.passage,
  });

  /// The mushaf the plan reads in: 'madinah' (later also 'indopak').
  final String mushaf;

  /// 'page' (the mushaf) or 'contextual' (a ruku at a time, with translations).
  final String view;

  /// Translations shown with the text; empty: Arabic only.
  final List<String> translations;

  final StudyUnit unit;

  PlanSettings copyWith({String? mushaf, String? view, List<String>? translations, StudyUnit? unit}) => PlanSettings(
    mushaf: mushaf ?? this.mushaf,
    view: view ?? this.view,
    translations: translations ?? this.translations,
    unit: unit ?? this.unit,
  );

  String toJson() => jsonEncode({'mushaf': mushaf, 'view': view, 'translations': translations, 'unit': unit.name});

  /// Reads stored settings; anything missing takes its default (old plans store '{}').
  static PlanSettings fromJson(String? json) {
    final m = json == null || json.isEmpty ? const <String, dynamic>{} : jsonDecode(json) as Map<String, dynamic>;
    return PlanSettings(
      mushaf: m['mushaf'] as String? ?? 'madinah',
      view: m['view'] as String? ?? 'page',
      translations: keptTranslations((m['translations'] as List? ?? const []).cast<String>()),
      unit: StudyUnit.parse(m['unit'] as String?),
    );
  }

  @override
  bool operator ==(Object other) =>
      other is PlanSettings &&
      other.mushaf == mushaf &&
      other.view == view &&
      other.unit == unit &&
      other.translations.join('\u0000') == translations.join('\u0000');

  @override
  int get hashCode => Object.hash(mushaf, view, unit, translations.join('\u0000'));
}
