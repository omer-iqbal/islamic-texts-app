"""Where the matn starts, for hadith Sanadset does not split (h01; guide: hadith-sources.md).

Sanadset's isnad/matn tags reach about 30,000 of our hadith through h01's alignment; 2,798
have none (Bukhari 4, Muslim's follow-up chains, hadith Sanadset merges or lacks), and the
app showed those all in the matn's colour. This model is trained, on each h01 run, on the
hadith Sanadset splits once (isnad then matn, every word tagged), and picks one boundary:

    score(b) = sum over words before b of log P(isnad | word)
             + sum over words from b of log P(matn | word)
             + 2 * (log-odds that the word before b ends an isnad
                    + log-odds that the word at b starts a matn)

b = 0 (no isnad) and b = len (all isnad) are allowed, without the boundary term. Words are
compared by their letters, without a leading wa-/fa- (wa-haddathana = haddathana).

Measured (2026-12-12) on a fifth of the split hadith held out (5,424): the boundary is
Sanadset's for 85.8%, and 96.8% of the words get Sanadset's part. Many misses are a
convention, not an error: whether "radiya llahu 'anhu" or a companion's own story ("kunna
...") opens the matn. On the 2,798 unsplit hadith: 2,727 split, 66 all matn
(continuations such as "thumma dakhaltu"), 5 all isnad.
"""

from __future__ import annotations

import math
from collections import Counter

WEIGHT = 2.0


def key(letters: str) -> str:
    return letters[1:] if letters[:1] in ("\u0648", "\u0641") and len(letters) > 3 else letters


def _norm(letters: str) -> str:
    return letters.translate(_NORM)


# alif maqsura, hamza seats: h01's letters (hadith_sources_check.letters) write al-mu'minin
# with a plain waw
_NORM = str.maketrans({"\u0649": "\u064A", "\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627",
                       "\u0624": "\u0648", "\u0626": "\u064A"})
_RADIYA, _ALLAH, _TAALA = "\u0631\u0636\u064A", "\u0627\u0644\u0644\u0647", "\u062A\u0639\u0627\u0644\u064A"
_SALLA = ["\u0635\u0644\u064A", _ALLAH, "\u0639\u0644\u064A\u0647", "\u0648\u0633\u0644\u0645"]
_ANHU = ["\u0639\u0646\u0647", "\u0639\u0646\u0647\u0627", "\u0639\u0646\u0647\u0645\u0627", "\u0639\u0646\u0647\u0645"]
_UMM, _MUMININ = "\u0627\u0645", "\u0627\u0644\u0645\u0624\u0645\u0646\u064A\u0646"
_ZAWJ, _NABI = "\u0632\u0648\u062C", "\u0627\u0644\u0646\u0628\u064A"
# longest first: radiya Allahu ['ta'ala] 'anhu / 'anha / 'anhuma / 'anhum; umm al-mu'minin;
# zawj al-nabi [salla Allahu 'alayhi wa-sallam]
HONORIFICS = sorted(
    [[_norm(w) for w in p] for p in [[_RADIYA, _ALLAH, a] for a in _ANHU] + [[_RADIYA, _ALLAH, _TAALA, a] for a in _ANHU]
    + [[_UMM, _MUMININ], [_ZAWJ, _NABI] + _SALLA, [_ZAWJ, _NABI]]], key=len, reverse=True)


def join_honorifics(letters: list[str], parts: list) -> tuple[list, int]:
    """Where the isnad ends at a narrator's name and the matn starts with an honorific of
    that narrator (radiya Allahu 'anhu, umm al-mu'minin, zawj al-nabi), the honorific joins
    the isnad, also when Sanadset cut it in the middle. Returns the new parts and the number
    of words moved."""
    ws, out, moved = [_norm(w) for w in letters], list(parts), 0
    for m in range(1, len(out)):
        if not (out[m - 1] == "isnad" and out[m] == "matn"):
            continue
        k = m
        while True:
            hit = next((n for p in HONORIFICS for o in range(len(p))
                        if all(out[j] == "isnad" for j in range(k - o, k)) and k - o >= 1
                        and ws[k - o:k] == p[:o] and ws[k:k + len(p) - o] == p[o:]
                        and all(out[j] == "matn" for j in range(k, k + len(p) - o))
                        for n in [len(p) - o]), 0)
            if not hit:
                break
            for j in range(k, k + hit):
                out[j] = "isnad"
            moved, k = moved + hit, k + hit
    return out, moved


class IsnadModel:
    def __init__(self) -> None:
        self.isnad, self.matn = Counter(), Counter()
        self.ends, self.starts, self.not_end, self.not_start = Counter(), Counter(), Counter(), Counter()
        self.hadith = 0

    def learn(self, letters: list[str], boundary: int) -> None:
        """One hadith split by Sanadset: its words' letters and the index of its first matn word."""
        ws = [key(w) for w in letters]
        for j, w in enumerate(ws):
            (self.isnad if j < boundary else self.matn)[w] += 1
        for i in range(1, len(ws)):
            (self.ends if i == boundary else self.not_end)[ws[i - 1]] += 1
            (self.starts if i == boundary else self.not_start)[ws[i]] += 1
        self.hadith += 1

    def _parts(self, w: str) -> tuple[float, float]:
        ti, tm = sum(self.isnad.values()) or 1, sum(self.matn.values()) or 1
        a = self.isnad[w] + 0.5 * ti / (ti + tm)
        m = self.matn[w] + 0.5 * tm / (ti + tm)
        return math.log(a / (a + m)), math.log(m / (a + m))

    def _edge(self, prev: str, cur: str) -> float:
        nb, nn = sum(self.ends.values()) + 1, sum(self.not_end.values()) + 1
        return WEIGHT * (math.log((self.ends[prev] + 0.1) / nb) - math.log((self.not_end[prev] + 0.1) / nn)
                         + math.log((self.starts[cur] + 0.1) / nb) - math.log((self.not_start[cur] + 0.1) / nn))

    def boundary(self, letters: list[str], end: int | None = None, matn_after: bool = False,
                 edges: bool = True) -> int:
        """Index of the first matn word among letters[:end] (end = all). matn_after: the words
        from end on are known matn, so a boundary at end itself scores its edge. edges=False
        scores the words' parts only: for an opening before a known isnad, where the edge
        term (trained on isnad -> matn) would cut a chain's last "'an" off as matn."""
        ws = [key(w) for w in letters]
        n = len(ws) if end is None else end
        li = [self._parts(w) for w in ws[:n]]
        pre = [0.0]
        for a, _ in li:
            pre.append(pre[-1] + a)
        suf = [0.0] * (n + 1)
        for j in range(n - 1, -1, -1):
            suf[j] = suf[j + 1] + li[j][1]
        best = (pre[0] + suf[0], 0)
        last = pre[n] + suf[n] + (self._edge(ws[n - 1], ws[n]) if matn_after and 0 < n < len(ws) else 0.0)
        best = max(best, (last, n))
        for i in range(1, n):
            best = max(best, (pre[i] + suf[i] + (self._edge(ws[i - 1], ws[i]) if edges else 0.0), i))
        return best[1]
