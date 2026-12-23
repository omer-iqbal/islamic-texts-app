"""d21 - al-Nihaya fi Gharib al-Hadith wa-l-Athar (Ibn al-Athir): Shamela's copy of al-Zawi and
al-Tanahi's edition, cut into entries at the copy's own contents titles, written to data/text/.

The user's yes to importing it (2026-12-23), after Lisan, as code/docs/arabic-dictionary-sources.md
ranked it: the standard dictionary of the hadith's vocabulary. The text is Shamela 4's copy (book 6151
= Shamela 23691) as it is: Tahir Ahmad al-Zawi and Mahmud Muhammad al-Tanahi's edition (al-Maktaba
al-'Ilmiyya, Beirut, 1399 AH / 1979, 5 volumes), the editors' footnotes apart. How the records are
cut, what is added and how it is proved: shamela_dict.py.

An entry is a title in parentheses, "(root)", of up to 8 letters: Ibn al-Athir heads each entry with
the letters of the words it explains, in the order of their letters as written (a foreign word in
full, as "(by$yArj)"). The copy leaves a few parentheses unclosed; an empty "()" is not an entry. The other titles (the letters' books,
the chapters "bab X with Y", the introduction) are heading records.

Usage (from the project root)
    python code/pipeline/d21_nihaya_import.py [--replace]

Writes (tracked by Git) data/text/dictionaries/nihaya/ilmiyya-1399/: text-01..05.md,
editor-01..05.md, entries.csv, pages.csv, edition.json; nihaya/corrections.csv (empty the first
time); output/reports/d21_nihaya_import.md, .json: counts and keys only, never text.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shamela_dict  # noqa: E402
from common import REPORTS_DIR, utf8_console  # noqa: E402

SCRIPT = "d21_nihaya_import.py"
def entry_root(title: str, depth: int) -> str | None:
    t = title.strip()
    letters = "".join(shamela_dict.LETTER.findall(t))
    if t.startswith("(") and 1 <= len(letters) <= 8:
        return letters
    return None


WORK = shamela_dict.Work(
    book="nihaya",
    edition={
        "id": "ilmiyya-1399",
        "book": "nihaya",
        "key": "nihaya:ilmiyya-1399",
        "title": "al-Nihaya fi Gharib al-Hadith wa-l-Athar",
        "author": "Ibn al-Athir (Majd al-Din al-Mubarak b. Muhammad, d. 606 AH)",
        "editor": "Tahir Ahmad al-Zawi and Mahmud Muhammad al-Tanahi",
        "publisher": "al-Maktaba al-'Ilmiyya",
        "place": "Beirut",
        "printing": "",
        "year": "1399 AH / 1979",
        "volumes": 5,
        "citation": "Ibn al-Athir, al-Nihaya fi Gharib al-Hadith wa-l-Athar, ed. al-Zawi and al-Tanahi (Beirut: "
                    "al-Maktaba al-'Ilmiyya, 1399 AH / 1979), <vol>:<page>",
    },
    shamela="nihaya/shamela4/6151",
    manifest="nihaya/shamela4-6151",
    copy={
        "name": "al-Maktaba al-Shamela 4, book 6151 (Shamela 23691)",
        "use": "the text: every page it has",
        "typing": "Shamela's typing of al-Zawi and al-Tanahi's edition; typed, not scanned",
        "from": "Hugging Face dataset AuthenticIlm/Shamela4_Full_DB",
        "vowels": "as the copy has them (the words explained vowelled)",
        "footnotes": "the editors' footnotes, kept apart, page by page",
        "checked": "no review stated; its card says the numbering is the print's",
    },
    entry_root=entry_root,
    script=SCRIPT,
)


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--replace", action="store_true", help="overwrite a different text (only after the user's yes)")
    a = ap.parse_args()
    r = shamela_dict.run(WORK, a.replace)
    shamela_dict.write_report(r, REPORTS_DIR / "d21_nihaya_import.md")
    print(f"{r['written']}: {r['entries']} entries, {r['records']} records, {r['pages_with_text']} pages; "
          f"errors: {len(r['errors'])}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
