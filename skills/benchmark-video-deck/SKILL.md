---
name: benchmark-video-deck
description: Turn model-benchmark evidence into a Chinese, video-ready 16:9 presentation or interactive HTML deck with concrete explanations, source-backed visuals, direct demos, speaker cues, and full visual QA. Use for benchmark storytelling; not for generic corporate slides.
---

# Benchmark Video Deck

Build a deck that helps the presenter explain a benchmark rather than merely read numbers.

## Decide the output

- Use PPTX when editable office distribution is the priority.
- Use an HTML deck when the presentation needs live charts, keyboard navigation, or direct links into local demos.
- If the user specifies a format, keep it. Do not replace a requested PPTX with a dashboard or vice versa.

For an HTML deck, [assets/video-deck-template](assets/video-deck-template) is a reusable 16:9 starting point. Adapt it; do not copy sample content unchanged.

## Build from evidence outward

1. Create a source map for every headline number, screenshot, external comparison, and cost claim.
2. Choose a narrative that moves from the user's question to the evidence and then to a practical decision. Read [references/story-and-writing.md](references/story-and-writing.md).
3. Give each scene one main claim plus enough concrete material to explain it: a number, chart, screenshot, task list, or comparison.
4. Put local results before community cross-hardware context. The audience should understand the tested machine before seeing other devices.
5. Explain what coding/Agent tasks actually were and why they were selected.
6. Keep speaker cues and the full script outside the visible slides. The deck, cue sheet, and script must share the same scene order and count.
7. If finished artifacts are part of the story, make each one directly openable from the deck. Read [references/demos-and-scripts.md](references/demos-and-scripts.md).

## Writing style

- Lead with a result in plain Chinese, then show the evidence and its meaning.
- Avoid a deck made of empty boxes, unexplained charts, one-line slogans, or repeated contrast formulas.
- Do not place generic warnings on every page. Put necessary assumptions in the source map, notes, or one concise methodology scene and keep the spoken conclusion direct.
- When the user accepts an approximate comparison, use it directly instead of turning the deck into a methodology or disclaimer lecture.
- Define Prefill, Decode, TTFT, cache, Swap, quantization, and speculative decoding when they first matter.
- Use exact task names and human descriptions rather than opaque IDs.
- Community pages should say what device/backend produced the result and what comparison the audience should take away.

## Visual and interaction QA

Read [references/visual-media-qa.md](references/visual-media-qa.md) before finalizing. At minimum:

- render every scene at 1920×1080;
- inspect every rendered scene, not only a contact sheet;
- test every interactive state and demo link;
- verify readable Chinese, correct crops, loaded media, no overflow/overlap, and no accidental low-resolution upscale;
- update scene counts in the deck, cue sheet, full script, index, and validator after reordering or inserting a scene.

For the included HTML template, run:

```bash
node scripts/validate_html_deck.mjs /absolute/path/to/index.html /absolute/path/to/review
```

The validator needs Playwright. Browser validation complements manual inspection; it does not replace judging whether an image actually explains the page.

## Deliverables

Return the deck, source map, concise per-scene cue sheet, optional full natural-language script, validation report/screenshots, direct demo paths, and a short presenter entrypoint. Do not embed the cue sheet or script into the deck unless the user asks.
