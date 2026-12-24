"""What the app tells readers about each tafsir edition: where the text comes from, what was left out,
and how it was checked. Used by t01_tafsir_import.py, which writes it as edition.json beside the text;
t02_tafsir_db.py copies it into tafsir_edition.about.

Facts measured on every import (checksums, the proof, vowel marks, passages) come in as arguments.
The comparison with other digital copies was measured once, on 2026-12-19 (tafsir-sources.md,
"Which copies are the same text"): the share of one copy's 5-word phrases (letters only, vowel
marks and punctuation set aside; a 1-in-16 sample) found in the other.
"""

from __future__ import annotations

SOURCE_NAME = "Shamela (al-Maktaba al-Shamila), Shamela 4 database"
DISTRIBUTOR = "the Hugging Face dataset AuthenticIlm/Shamela4_Full_DB"

# Per edition: the author's death, why the text is public domain, what was left out in plain words,
# how the ayahs are found, and the other copies compared (share of ours in theirs, theirs in ours).
FACTS = {
    "tabari-hajr-1422": {
        "author_died": "310 AH (923 CE)",
        "public_domain": "Al-Tabari died in 310 AH (923 CE); his text is in the public domain.",
        "left_out": [
            "the editor's introduction (182 pages)",
            "all footnotes: the editor's notes on the manuscripts and the sources of the reports",
        ],
        "ayahs": "Shamela marks where the commentary on each ayah begins; the app follows those marks.",
        "other_copies": {
            "shamela4-38": (0.833, 0.842), "openiti-JK000164": (0.864, 0.868),
            "openiti-Shamela0000043": (0.812, 0.818), "openiti-Shamela0007798": (0.776, 0.775),
            "openiti-Shia002468Vols": (0.859, 0.865), "openiti-Tafsir01001": (0.828, 0.865),
            "quranpedia-4": (0.811, 0.62),
        },
    },
    "ibnkathir-tayba-1420": {
        "author_died": "774 AH (1373 CE)",
        "public_domain": "Ibn Kathir died in 774 AH (1373 CE); his text is in the public domain.",
        "left_out": [
            "the editor's introduction (55 pages)",
            "all footnotes: the editor's notes on the manuscripts and the sources of the hadith",
        ],
        "ayahs": ("This copy has no marks for the ayahs. Ibn Kathir prints each group of ayahs in full "
                  "before explaining it, so the app finds where each ayah is printed, in the Quran's order."),
        "other_copies": {
            "shamela4-1344": (0.871, 0.865), "shamela4-1346": (0.885, 0.883), "shamela4-6094": (0.838, 0.851),
            "openiti-JK000161": (0.726, 0.748), "openiti-ShamAY0034045": (0.72, 0.765),
            "openiti-ShamAY0034063": (0.762, 0.796), "openiti-Shamela0008473": (0.943, 0.942),
            "openiti-Shamela0023604": (0.799, 0.781), "openiti-Shia002658Vols": (0.778, 0.783),
            "openiti-Tafsir01007": (0.764, 0.805), "quranpedia-136": (0.954, 0.817), "quranpedia-331": (0.794, 0.751),
        },
    },
    "kashshaf-kitabarabi-1407": {
        "author_died": "538 AH (1144 CE)",
        "public_domain": ("Al-Zamakhshari died in 538 AH (1144 CE). The notes in the margins are by Ibn al-Munayyir "
                          "(d. 683 AH / 1284 CE), Ibn Hajar (d. 852 AH / 1449 CE) and Muhammad 'Ilyan al-Marzuqi "
                          "(d. 1355 AH / 1936 CE). All are in the public domain."),
        "left_out": [
            "133 margin notes signed by the print's corrector, whose dates are not known",
        ],
        "ayahs": "The print heads each passage with its surah and ayahs; the app follows those headings.",
        "other_copies": {
            "openiti-JK001496": (0.879, 0.877), "openiti-ShamAY0034052": (0.869, 0.858),
            "openiti-Shamela0023627": (0.983, 0.979), "openiti-Shia002352Vols": (0.853, 0.88),
            "openiti-Tafsir01002": (0.821, 0.912), "quranpedia-346": (0.974, 0.679),
        },
    },
    "razi-ihya-1420": {
        "author_died": "606 AH (1210 CE)",
        "public_domain": ("Fakhr al-Din al-Razi died in 606 AH (1210 CE); his text, and its completion by a later "
                          "scholar, are in the public domain. This print reproduces an older Egyptian print without "
                          "a modern editor's changes."),
        "left_out": [
            "the footnotes (349 pages), signed by an unnamed corrector",
        ],
        "ayahs": "The print heads each passage with its surah and ayahs; the app follows those headings.",
        "other_copies": {
            "openiti-JK006478": (0.936, 0.928), "openiti-Masaha002591Vols": (0.91, 0.945),
            "openiti-ShamAY0031578": (0.977, 0.966), "openiti-Shamela0023635": (0.979, 0.971),
            "openiti-Shia002579Vols": (0.948, 0.946), "openiti-Tafsir01004": (0.938, 0.953),
            "quranpedia-352": (0.978, 0.968),
        },
    },
    # Added 2026-12-22; not yet compared with other digital copies.
    "baghawi-tayba-1417": {
        "author_died": "516 AH (1122 CE)",
        "public_domain": "Al-Baghawi died in 516 AH (1122 CE); his text is in the public domain.",
        "left_out": [
            "the editors' introduction (vol. 1, pp. 5-32): their study of al-Baghawi's method, his life and the "
            "manuscripts",
            "all footnotes: the editors' notes on the manuscripts and the sources of the hadith",
        ],
        "ayahs": ("This copy has no marks for the ayahs. Al-Baghawi prints each group of ayahs in full before "
                  "explaining it, so the app finds where each ayah is printed, in the Quran's order. A surah's "
                  "opening ayahs that are too short to be found by their words are taken from the bracket that "
                  "prints them with their numbers."),
        "other_copies": {},
    },
    "qurtubi-misriyya-1384": {
        "author_died": "671 AH (1273 CE)",
        "public_domain": "Al-Qurtubi died in 671 AH (1273 CE); his text is in the public domain.",
        "left_out": [
            "the editors' introduction to the second printing and their life of al-Qurtubi (6 pages)",
            "all footnotes: the editors' notes on the manuscripts and the sources",
        ],
        "ayahs": "The print heads each passage with its surah and ayahs; the app follows those headings.",
        "other_copies": {},
    },
    "bahr-fikr-1420": {
        "author_died": "745 AH (1344 CE)",
        "public_domain": "Abu Hayyan died in 745 AH (1344 CE); his text is in the public domain.",
        "left_out": [
            "the publisher's introduction (vol. 1, pp. 3-8)",
            "all footnotes (the publisher's)",
        ],
        "ayahs": ("The print heads each section with its surah and ayahs, often a long group of ayahs that Abu Hayyan "
                  "explains word by word and then ayah by ayah; the app follows those headings, so a passage can be "
                  "long."),
        "other_copies": {},
    },
}
SAME_TYPING = 0.9   # a copy that holds this share of ours both ways is the same typing


def copy_label(copy_id: str) -> str:
    """Where another copy comes from, in plain words."""
    src, _, ref = copy_id.partition("-")
    if src == "shamela4":
        return f"another edition in Shamela (book {ref} of the Shamela 4 database)"
    if src == "quranpedia":
        return f"Quranpedia (book {ref})"
    for prefix, name in (("JK", "al-Jami' al-Kabir"), ("ShamAY", "an older Shamela release"),
                         ("Shamela", "an older Shamela release"), ("Shia", "a Shi'i online library"),
                         ("Masaha", "al-Masaha"), ("Tafsir", "altafsir.com")):
        if ref.startswith(prefix):
            return f"{name}, as kept by OpenITI ({ref})"
    return copy_id


def record(ed: dict, source: dict, checks: dict) -> dict:
    """The edition's record for the app. source: the dataset revision, the files and whether each
    matched its published checksum. checks: what this import measured (counts)."""
    f = FACTS[ed["id"]]
    others = [{"copy": c, "from": copy_label(c), "ours_found_in_it": a, "its_found_in_ours": b,
               "same_typing": a >= SAME_TYPING and b >= SAME_TYPING}
              for c, (a, b) in f["other_copies"].items()]
    same = sum(1 for o in others if o["same_typing"])
    marks = checks["marks_per_letter"]
    vowels = "fully vowelled" if marks >= 0.6 else "partly vowelled" if marks >= 0.25 else "lightly vowelled"
    moved = checks.get("volumes_corrected", 0)
    all_ok = all(x["matches_published_checksum"] for x in source["files"])
    about = [
        f"{ed['title']}, by {ed['author_name']}. The text is that of the printed edition: {ed['print']}. "
        f"It was typed by the Shamela library (al-Maktaba al-Shamila, book {ed['shamela_id']}).",
        f"Copied unchanged. The text here is Shamela's, exactly as downloaded from {DISTRIBUTOR} "
        f"(version of {source['revision_date']}). The downloaded file "
        f"{'matched' if all_ok else 'did NOT match'} the checksum its publisher gives. Only two things were "
        "added: page markers, so that every passage can be cited by the print's volume and page, and a heading "
        "for each passage. Line breaks were written in the standard form. On every import a check proves that "
        "the stored text gives back the downloaded text, character for character, apart from what is listed "
        "below as left out."
        + (f" {moved} pages that Shamela puts under the wrong volume are cited by the print's volume, as a scan of the "
           "print shows it; their words are unchanged." if moved else ""),
        f["public_domain"],
        "Left out: " + "; ".join(f["left_out"]) + ".",
        f["ayahs"] + (f" {checks['ayahs_nearby']} ayahs fall in no passage's range; each is shown with the passage "
                      "nearest to it." if checks["ayahs_nearby"] else ""),
        f"Vowel marks: {vowels} ({marks:.2f} marks per letter). They may have been added by Shamela rather "
        "than taken from the print.",
        (f"Compared with {len(others)} other digital copies of this work: {same} share this typing (at least "
         f"{SAME_TYPING:.0%} of sampled phrases in common both ways, vowel marks and punctuation set aside); the "
         "others are different typings or editions, so differences there are expected." if others
         else "Not yet compared with other digital copies of this work."),
        "Not yet checked against the printed book by a person.",
    ]
    return {
        "edition_id": ed["id"],
        "work": {"title": ed["title"], "author": ed["author_name"], "author_died": f["author_died"]},
        "print": ed["print"],
        "public_domain": f["public_domain"],
        "source": {"name": SOURCE_NAME, "distributor": DISTRIBUTOR, **source},
        "left_out": f["left_out"],
        "import": {
            "script": checks["script"], "version": checks["version"],
            "unchanged": "the copy's text, character for character",
            "added": ["page markers <page n=\"V:P\"/>", "a heading per passage (its key)"],
            "line_breaks": "Shamela's CR written as LF",
            **({"volume_numbers_corrected": moved} if moved else {}),
            "proof": "passed: the stored files give back every kept page and note of the download",
            "pages_kept": checks["pages_kept"], "pages_left_out": checks["pages_left_out"],
            "margin_notes_left_out": checks["margin_notes_left_out"],
        },
        "ayah_links": {"method": ed["ayahs_by"], "explained": f["ayahs"], "passages": checks["passages"],
                       "ayahs_in_no_passage": checks["ayahs_nearby"], "ayahs_in_two_passages": checks["ayahs_twice"]},
        "vowel_marks": {"per_letter": round(marks, 3), "note": "may have been added by Shamela, not the print"},
        "other_copies": ({"compared": "2026-12-19", "method": "share of 5-word phrases (letters only), 1-in-16 sample",
                          "copies": others} if others else {"compared": None, "copies": []}),
        "checked_by_a_person": None,
        "about": about,
    }
