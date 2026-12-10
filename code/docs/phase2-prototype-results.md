# Phase 2 prototype: results (2026-12-10)

Flutter 3.50.2 app `mushaf_study` (code/app), all 604 V1 pages in the
KFGQPC page fonts, measured on a Samsung Galaxy A16 (SM-A165F).
APK: `output/app/mushaf-study-prototype.apk` (release, arm64, 95 MB compressed;
it holds content.sqlite 33 MB, lane.sqlite 88 MB and the 604 page fonts, 92 MB).

Commits: 156d354 and c4d8fb7 (script 10 layout and V1 glyphs), fb78382
(app_bundle.py), b32b9dd (prototype), 3860a12 (page-turn work, Skia, perf test).

How it was measured: the app writes `PERF` lines to logcat. Frame timings come
from `flutter drive --profile` with integration_test/perf_test.dart, which
writes build/perf.json. Copies of the runs are in output/reports/app_perf_run*.json.
Cold starts were timed with `am start -W`.

| Criterion | Target | Result | Verdict |
|---|---|---|---|
| Cold start to surah list | < 1.5 s | Normal start: 352-369 ms (`am start` TotalTime), list drawn 149-156 ms after main (5 runs). First launch, which copies the 33 MB content DB: 791 ms, list 716 ms after main. | Pass |
| Verse screen open | < 200 ms | 26-98 ms from tap to first frame (all runs) | Pass |
| Word screen open | < 200 ms | 38-124 ms, Lane entries shown 21-96 ms | Pass |
| Surah list scroll at 60 fps | no dropped frames | 0-1 frames over 16.7 ms out of about 400; p99 raster 9 ms | Pass |
| Page turns at 60 fps | no dropped frames | Skia: 0-2 slow frames per turn (out of about 20). The slow frame is the first one, when a page's font glyphs are first drawn (raster 30-60 ms). Impeller (Flutter's default): 4-8 slow frames per turn, raster up to 85 ms. | Close, not met |
| Verse tap on a page at 60 fps | no dropped frames | 2-4 slow frames as the Verse screen slides in (first frame of new glyphs) | Close, not met |

Other checks:
- Pages 2 and 3 were checked by screenshot against print: line breaks,
  justification, surah header, basmala and ayah markers look right.
- In the test, pages 1, 50 and 604 drew their words, and words on pages 50
  and 604 were tapped through to the Verse and Word screens. Those pages were
  not screenshot-checked.
- A real swipe (adb `input swipe`, left to right) turned page 2 to page 3 in
  the release build (Impeller build). Not yet checked by hand: swiping back,
  and the feel of the Skia build. The phone locked before that check.
- Lane: 1,279 of 1,642 QAC roots match exactly; the rest wait for script 07.
- Page fonts stay loaded once used (154 KB each on average). Paging through
  the whole Quran in one session would hold about 92 MB. Worth an LRU later.

## What was changed to get here
1. One paragraph per mushaf line (word spans with tap recognisers) instead of
   a widget per word; page layout measured once per page and cached.
2. After each swipe, the neighbour pages are drawn once hidden under the
   current page, so their glyphs are cached before the next swipe.
3. Android renderer set to Skia in AndroidManifest.xml. **Risk:** Flutter logs
   that the Impeller opt-out is deprecated and "going to go away in an
   upcoming Flutter release".

## Recommendation: keep Flutter
- Start-up and screen opening pass with a wide margin (3-10x under target).
- The exact-print V1 rendering works with all 604 page fonts.
- Search, Verse, Word and Lane screens took little code.
- The remaining jank is one or two frames when a page's font is drawn for the
  first time. It is a glyph-cache cost, not a layout or data cost, and has a
  known fix within Flutter: render the neighbour pages to images while idle
  (RepaintBoundary.toImage) and show the image during the swipe. That also
  removes the Skia dependency before the opt-out is removed.
- Trying React Native would cost the week again to answer one frame per turn.
  React Native's native text stack might draw new fonts faster, but it would
  need its own way to load 604 fonts on demand. Revisit only if pre-rendered
  pages still drop frames under Impeller.

Next steps for Phase 3 (not done here):
- Pre-render the neighbour pages to images and re-measure under Impeller.
- If any frames still drop, file the Flutter issue the opt-out warning asks
  for.
