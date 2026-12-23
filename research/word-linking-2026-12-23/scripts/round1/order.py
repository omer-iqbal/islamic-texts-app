"""Counts only: does farahidi read a word whose vowel comes before its shadda, and how often each text stores that order."""
import re, sqlite3, sys
sys.path.insert(0, "code/pipeline"); sys.path.insert(0, sys.argv[1])
import eval_lookup as ev
import farahidi
an = farahidi.Analyzer()
for k, w in {"ummuka shadda-first": "\u0623\u064f\u0645\u0651\u064f\u0643\u064e",
             "ummuka vowel-first": "\u0623\u064f\u0645\u064f\u0651\u0643\u064e",
             "ash-shamsi vowel-first": "\u0627\u0644\u0634\u064e\u0651\u0645\u0652\u0633\u0650"}.items():
    print(k, len(an.analyze(w)))
SH = "\u0651"
c = sqlite3.connect(f"{ev.ASSETS}/commentary.sqlite"); l = sqlite3.connect(f"{ev.ASSETS}/lane.sqlite")
t2 = sqlite3.connect(f"{ev.ASSETS}/tafsir.sqlite")
for name, q, db in [("fath", "SELECT text FROM hadith_commentary WHERE edition_id LIKE 'fath%' LIMIT 3000", c),
                    ("other", "SELECT text FROM hadith_commentary WHERE edition_id NOT LIKE 'fath%' LIMIT 3000", c),
                    ("tafsir", "SELECT text FROM tafsir_passage WHERE edition_id LIKE 'tabari%' LIMIT 3000", t2),
                    ("lisan", "SELECT text FROM lisan_record LIMIT 3000", l)]:
    vf = sf = 0
    for (t,) in db.execute(q):
        vf += len(re.findall("[\u064B-\u0650\u0652]" + SH, t)); sf += len(re.findall(SH + "[\u064B-\u0650\u0652]", t))
    print(name, "vowel then shadda", vf, "shadda then vowel", sf)
