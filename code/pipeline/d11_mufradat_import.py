"""d11 - al-Mufradat fi Gharib al-Qur'an (al-Raghib al-Isfahani): Shamela's copy of Dawudi's edition,
cut into root entries at the copy's own contents titles, written to data/text/.

The user's yes to importing it (2026-12-23), after Lisan, as code/docs/arabic-dictionary-sources.md
ranked it: the dictionary of the Quran's own vocabulary. The text is Shamela 4's copy (book 6119 =
Shamela 23636) as it is: Safwan 'Adnan Dawudi's edition (Dar al-Qalam / al-Dar al-Shamiyya, 1st
printing 1412 AH, one volume), the editor's footnotes apart. How the records are cut, what is added
and how it is proved: shamela_dict.py.

An entry is a title one level under a book (kitab) title that is a word of up to 6 letters: al-Raghib
heads each entry with its root (or the particle) as written. The other titles (the books, the
editor's introduction, the indexes) are heading records.

Usage (from the project root)
    python code/pipeline/d11_mufradat_import.py [--replace]

Writes (tracked by Git) data/text/dictionaries/mufradat/dar-al-qalam-1412/: text-01.md,
editor-01.md, entries.csv, pages.csv, edition.json; mufradat/corrections.csv (empty the first time);
output/reports/d11_mufradat_import.md, .json: counts and keys only, never text.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shamela_dict  # noqa: E402
from common import REPORTS_DIR, utf8_console  # noqa: E402

SCRIPT = "d11_mufradat_import.py"
ROOT_TITLE = re.compile(f"[{shamela_dict.LET}\u064B-\u0652\u0670 ]+")


def entry_root(title: str, depth: int) -> str | None:
    t = title.strip()
    if depth == 1 and ROOT_TITLE.fullmatch(t) and 1 <= len(shamela_dict.LETTER.findall(t)) <= 6:
        return "".join(shamela_dict.LETTER.findall(t))
    return None


WORK = shamela_dict.Work(
    book="mufradat",
    edition={
        "id": "dar-al-qalam-1412",
        "book": "mufradat",
        "key": "mufradat:dar-al-qalam-1412",
        "title": "al-Mufradat fi Gharib al-Qur'an",
        "author": "al-Raghib al-Isfahani (al-Husayn b. Muhammad, d. c. 502 AH)",
        "editor": "Safwan 'Adnan Dawudi",
        "publisher": "Dar al-Qalam / al-Dar al-Shamiyya",
        "place": "Damascus / Beirut",
        "printing": "1st",
        "year": "1412 AH",
        "volumes": 1,
        "citation": "al-Raghib al-Isfahani, al-Mufradat fi Gharib al-Qur'an, ed. Safwan 'Adnan Dawudi, 1st printing "
                    "(Damascus / Beirut: Dar al-Qalam / al-Dar al-Shamiyya, 1412 AH), <page>",
    },
    shamela="mufradat/shamela4/6119",
    manifest="mufradat/shamela4-6119",
    copy={
        "name": "al-Maktaba al-Shamela 4, book 6119 (Shamela 23636)",
        "use": "the text: every page it has",
        "typing": "Shamela's typing of Dawudi's edition; typed, not scanned",
        "from": "Hugging Face dataset AuthenticIlm/Shamela4_Full_DB",
        "vowels": "as the copy has them (the Quran quotations vowelled, the rest lightly)",
        "footnotes": "the editor's footnotes, kept apart, page by page",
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
    shamela_dict.write_report(r, REPORTS_DIR / "d11_mufradat_import.md")
    print(f"{r['written']}: {r['entries']} entries, {r['records']} records, {r['pages_with_text']} pages; "
          f"errors: {len(r['errors'])}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
