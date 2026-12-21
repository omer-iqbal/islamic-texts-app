# Translating the classical texts with AI: local models first (research, 2026-12-21)

The user's question (2026-12-21): can a model running on this PC translate the classical Arabic texts
(tafsir, hadith commentary, dictionary) into English well enough, before paying for the cloud? Urdu
comes later. If no local model is good enough for English, the local approach is dropped. Speed does
not matter: a good model can run for weeks. **Research only: nothing installed or run yet.**

## 1. The PC

| Part | What it has |
| --- | --- |
| GPU | NVIDIA GeForce RTX 5080 Laptop, **16 GB VRAM** (Blackwell, driver 591.91) |
| CPU | Intel Core Ultra 9 275HX, 24 cores |
| RAM | 32 GB DDR5-5600 |
| Disk | 498 GB free on C: |
| AI runtimes | none installed (no Ollama, LM Studio or llama.cpp) |

What fits:

- **In VRAM:**
  - a dense model up to about 14B at Q8;
  - about 27B at Q4, which is tight and leaves little room for context;
  - mixture-of-experts (MoE) models with about 3–4B active weights, at Q4 (Gemma 4 26B-A4B's QAT build is about 15 GB).
- **With the experts in RAM:** larger MoE models (30–36B total, 3–4B active) run well. Use llama.cpp `--n-cpu-moe`; LM Studio and Ollama wrap llama.cpp.
- **Dense models over 16 GB** (Gemma 4 31B, 32B models) run with part of the model in RAM. That is slow, but speed does not matter here.
- **Build requirement:** Blackwell needs CUDA 12.8 or later. vLLM would need WSL2 and adds nothing for one user.

## 2. How much text

Arabic words in `data/text`, counted on 2026-12-21. Tags are excluded and no text was printed.

| Work | Arabic words |
| --- | ---: |
| al-Tabari | 2,800,190 |
| al-Razi | 2,911,940 |
| Ibn Kathir | 1,511,764 |
| al-Kashshaf (margins not counted) | 760,453 |
| **Tafsir, all four** | **7,984,347** |
| Fath al-Bari | 3,760,257 |
| Lisan al-Arab | 3,072,240 |
| **All** | **about 14.8 million** |

## 3. The finding that changes the question: the cloud is cheaper than expected

**Rough cost to translate everything into English once** (Message Batches, 50% off).

Assumptions, all estimates to be measured with `count_tokens` on samples:

- **Input:** about 2–3 tokens per Arabic word, so about 30–45M tokens.
- **Output:** about 1.4 English words per Arabic word, so about 26M tokens.
- **Thinking and prompt overhead:** about 20% more.
- **Prices:** from the cached price table of 2026-11-03; check them before spending.

| Model (batch price per 1M tokens, in / out) | All 14.8M words | Tafsir only |
| --- | ---: | ---: |
| Claude Opus 5.5 ($2 / $10) | about $400 (range $300–600) | about $220 |
| Claude Sonnet 5.5 ($1 / $5) | about $200 | about $110 |
| Claude Haiku 5.5 ($0.05 / $0.25) | **about $10** | about $5 |

Urdu costs about as much again, or somewhat more, because Urdu takes more tokens.

**The same work locally:**

- **Speed:** estimated, not measured. A 26B-A4B MoE in VRAM might write 40–80 tokens a second, which is about 4–8 days of continuous running for 26M output tokens. An offloaded dense 31B at about 10–15 tokens a second takes about 3–4 weeks.
- **Electricity:** about 0.2 kW for 100–700 hours, a few dollars to about $30.
- **Wear:** weeks of full load on a laptop.

**So the eval should compare all options, not only local models.** It should include Claude Haiku 5.5 and Sonnet 5.5 as candidates beside the local models. The question becomes: what is the cheapest option that meets the quality bar? If Haiku 5.5 passes, the whole corpus costs about $10 per language, and the local route saves almost nothing. If only Opus passes, local models matter only if one of them gets close to it.

## 4. Candidate local models

Survey of 2026-12-21. **No published benchmark tests open models on translating classical Arabic religious prose** (tafsir, sharh, lexicon). Every claim about quality below is indirect, so our own eval decides.

| Model | Size | Licence | Fit | Arabic evidence | Urdu |
| --- | --- | --- | --- | --- | --- |
| **Gemma 4 26B-A4B** (Apr 2026) | 25B total, 3.8B active | Apache 2.0 | about 15 GB as QAT: all in VRAM | 140+ languages; nothing on classical Arabic | probably |
| Gemma 4 31B | 31B dense | Apache 2.0 | about 18–20 GB at Q4: partly in RAM | strong in general translation tests (not Arabic); weak on long context in one vendor test | probably |
| **Qwen3.6-35B-A3B** / Qwen3.6-27B | 35B total, 3B active / 27B | Apache 2.0 | MoE with experts in RAM / tight at Q4 | 200 languages; nothing on classical Arabic; run without thinking | probably |
| **Hy-MT2-30B-A3B** (Tencent, May 2026) | 30B total, 3B active, 256K context | uncertain: check | experts in RAM; GGUF builds uncertain | dedicated translation model, 33 languages; strong claims by its makers | earlier Hunyuan-MT lists Urdu |
| HY-MT1.5-7B / Hunyuan-MT-7B | 7B | Tencent community licence | fits easily | translation model, Arabic and Urdu | yes |
| **Jais-3-32B** / Jais-3-36B-A4B (Oct 2026) | 32B / 36B MoE | Apache 2.0 | with offload | Arabic-native; Jais-2 was strong on hadith questions (IslamicMMLU) | no: Arabic and English only |
| Fanar-2-27B (QCRI) | 27B (Gemma 3 base) | Apache 2.0 (+ Gemma terms?) | tight at Q4 | Arabic-native; IslamicMMLU 54% | no |
| TranslateGemma 12B / 27B | Gemma 3 base | Gemma terms | fits | **input capped at 2K tokens**; Arabic coverage unclear | unverified |
| MiLMMT-46-12B (Xiaomi) | 12B | Gemma terms | fits | claims to beat other translation models; Arabic and Urdu | yes |
| Tiny Aya (Cohere) | 3.35B | uncertain | fits | 70+ languages; one variant aimed at South Asia | yes (for the Urdu step) |
| gpt-oss-20b | 21B MoE | Apache 2.0 | about 13 GB | weak in Arabic by anecdotal reports | weak |

Dropped:

- Tower+ has no Arabic.
- Mutarjim's weights are not released.
- Cohere North Translate is too big and non-commercial.
- NLLB and MADLAD translate only single sentences, so they are a baseline at most.

**Try first:**

1. Gemma 4 26B-A4B, then Gemma 4 31B as the step up in quality.
2. Qwen3.6-35B-A3B, run without thinking.
3. Hy-MT2-30B-A3B, once a GGUF build and its licence are confirmed, with HY-MT1.5-7B as the fallback.
4. Jais-3-32B or Fanar-2-27B, Arabic-native, for English only.
5. Later, for Urdu: MiLMMT-46-12B and Tiny Aya.

Sources:

- [Gemma 4](https://blog.google/innovation-and-ai/technology/developers-tools/gemma-4/), and [Gemma 4 on 16 GB](https://unsloth.ai/docs/models/gemma-4)
- [Qwen3.6](https://www.alibabacloud.com/blog/603063)
- [Hy-MT2 paper](https://arxiv.org/abs/2605.22064) and [model page](https://huggingface.co/tencent/Hy-MT2-30B-A3B)
- [Jais 3](https://huggingface.co/inception42/Jais-3-7B)
- [Fanar 2](https://arxiv.org/abs/2603.16397)
- [TranslateGemma](https://huggingface.co/google/translategemma-12b-it)
- [MiLMMT](https://arxiv.org/abs/2602.11961)
- [Tiny Aya](https://docs.cohere.com/docs/tiny-aya)
- [IslamicMMLU](https://arxiv.org/html/2603.23750v2)
- [ATHAR](https://arxiv.org/abs/2407.19835): 66k classical Arabic–English pairs; GPT-4o and Llama were weak on it.
- [Khair & Sawalha](https://aclanthology.org/2025.clrel-1.5): 250k Shamela pages translated with gpt-4o-mini, checked only weakly.
- [IslamicEval 2025](https://aclanthology.org/2025.arabicnlp-sharedtasks.67): models misquote ayahs and hadith.

## 5. The evaluation

The user's design:

- Claude translates a set of eval passages once, and the results are stored locally.
- The local models translate the same passages.
- Claude judges each local translation against the stored reference.
- Later rounds run only the new local outputs.

**The design is sound, with one change: judge against the Arabic, not against Claude's wording.** A single reference translation penalises valid alternatives and rewards Claude's own style. LLM judges are known to favour their own output, most of all when translating into English ([paper](https://arxiv.org/abs/2509.26600)). So:

1. **Eval set:** about 80–120 passages of 200–400 words each, split by type so that each type gets a score of its own:
   - linguistic and grammatical discussion (Kashshaf, Razi);
   - reports with isnads (Tabari, Fath al-Bari);
   - theological argument (Razi);
   - heavy quotation of the Quran (Ibn Kathir);
   - quoted poetry (shawahid: Lisan, Kashshaf);
   - fiqh discussion (Fath al-Bari);
   - dictionary entries (Lisan);
   - margin notes (Kashshaf).

   Keep a held-out test split, so that prompt tuning does not overfit. About 30k words in all.
2. **Reference, made once:** Claude Opus 5.5 at high effort. Store the source keys, the prompt version and the output, and track them in Git, because it is paid for once. Keep it as a hint to the judge, not the answer key.
3. **Judge:** Claude, MQM-style ([GEMBA-MQM](https://arxiv.org/abs/2508.14909)). It sees the Arabic, the candidate and the reference hint, and marks error spans:
   - mistranslation, omission, addition;
   - a term of art rendered wrongly;
   - a Quran quote paraphrased or misquoted;
   - a narrator's name or an isnad formula garbled;
   - an honorific dropped or inconsistent;
   - poor fluency.

   Each error is marked minor, major or critical. The score is a weighted error count per 100 words, plus a count of critical errors.
4. **Cache every judgment** by a hash of (source, candidate, judge prompt version), so each output is judged once. A new local model costs only its own judgments.
5. **Calibrate the judge with people:**
   - The user, or a reader of Arabic they trust, checks 10–15 judged passages: do the errors Claude marks match theirs?
   - The ATHAR pairs give a human-translated check on general classical prose.
   - Optionally, local xCOMET or MetricX as a cheap pre-filter. They were trained on news text, so they are not decisive here.
6. **Decision rule:** a model passes for a text type when its error score is within an agreed margin of Opus's, and it makes no critical errors in more than about 5% of passages. Both thresholds are set after calibration.
   - **If no local model passes for English, the local route is dropped.**
   - Haiku 5.5 and Sonnet 5.5 are judged the same way, so the cheapest passing option wins.

**Cost of the eval:**

- **The reference:** about 30k words through Opus, about $1–2.
- **Judging:** about 10 candidates × 100 passages = 1,000 judgments, each about 3k tokens in and 1k out on Opus batch, about $15–20.
- **A later round** for one new model: about $2.

## 6. A better production approach than "one model translates everything"

- **Chunk by paragraph**, giving the model the passage around it as context. Check that segment counts and lengths match, so that a model that drops or summarises sentences is caught. Long passages are where local models fail.
- **Do not let the model translate the Quran.** Mark Quran quotations and show the app's stored translation instead. Finding quotations is the work the user deferred, and it becomes worth doing here.
- **Keep a fixed glossary,** sent with every request and cached: terms of art, how isnad formulas are rendered, the style for honorifics, and the transliteration of narrators' names.
- **Lisan al-Arab is about Arabic words.** Keep headwords, quoted forms and verses in Arabic, and translate only the explanation.
- **Hybrid, if a local model is close but not quite good enough:** the local model drafts everything, and a cheap Claude judge (Haiku) scores every passage. Only the flagged passages, perhaps 10–20%, go to Sonnet or Opus to be redone. A study on classical Pali found that reviewing the riskiest 10% caught about 80% of errors ([paper](https://arxiv.org/abs/2609.14963)). That study was not on Arabic.
- **Where translations live:** a translation is a new type of text. CLAUDE.md asks the user first about any new type of text: where it is stored, how it is keyed (for example `quran:2:255:razi-ihya-1420:en-<model>`), and how readers are told it is machine-made.

## 7. Next steps, each needing the user's yes

1. **Install a runtime:** LM Studio (simplest on Windows) or llama.cpp with a CUDA 12.8 build.
2. **Download 3–5 models,** about 15–20 GB each, about 80 GB in all.
3. **Claude API access** for the reference and the judge: `ant auth login` or an API key, with a budget of about $25 for the first round.
4. **Choose the eval passages** by key (no text printed), write the judge prompt and the glossary, and calibrate with the user on 10–15 passages.
