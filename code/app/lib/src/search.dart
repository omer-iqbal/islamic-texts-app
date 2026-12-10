import 'arabic.dart';

/// What the surah list's search box asks for (plan section 2):
/// `2:255` or `\u0662:\u0662\u0665\u0665` a verse, `p 50` / `\u0635 \u0665\u0660` a page, a bare number a
/// surah, anything else a name.
sealed class Query {
  const Query();

  static Query parse(String raw) {
    final s = asciiDigits(raw.trim());
    final verse = RegExp(r'^(\d{1,3})\s*[:.\u060C]\s*(\d{1,3})$').firstMatch(s);
    if (verse != null) return VerseQuery(int.parse(verse[1]!), int.parse(verse[2]!));
    final page = RegExp(
      '^(?:p|page|pg|\u0635|\u0635\u0641\u062D\u0629)\\s*\\.?\\s*(\\d{1,3})\$',
      caseSensitive: false,
    ).firstMatch(s);
    if (page != null) return PageQuery(int.parse(page[1]!));
    if (RegExp(r'^\d{1,3}$').hasMatch(s)) return SurahQuery(int.parse(s));
    return NameQuery(s);
  }
}

class VerseQuery extends Query {
  const VerseQuery(this.surah, this.ayah);
  final int surah, ayah;
}

class PageQuery extends Query {
  const PageQuery(this.page);
  final int page;
}

class SurahQuery extends Query {
  const SurahQuery(this.surah);
  final int surah;
}

class NameQuery extends Query {
  const NameQuery(this.text);
  final String text;
}
