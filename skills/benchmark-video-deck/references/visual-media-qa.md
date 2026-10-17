# Visual and media QA

## 16:9 video target

Design and validate at 1920×1080. Keep essential content inside a safe margin of roughly 64–96 px. Recommended minimums for recorded video:

- main title: about 64–100 px;
- section label: 18–24 px;
- body and chart labels: 24–32 px when space permits;
- sources/controls: at least 16–18 px.

View the deck at normal recording size. A font that is technically present but unreadable in a YouTube player is a failed slide.

## Screenshots

Use screenshots that prove the claim:

- capture the actual community/model/pricing page;
- translate the actual page when Chinese presentation requires it;
- crop around the relevant row, post, graph, or price rather than the site header or blank page;
- retain enough browser/site context to identify the source;
- keep the original uncropped capture separately;
- avoid enlarging a raster image beyond about 1.5× unless the result remains clearly readable.

Do not use a screenshot merely because it is related. If the viewer cannot tell what to look at in one glance, crop tighter or add a restrained highlight/caption.

## Charts

- label the metric and unit on the chart;
- use actual prompt tokens rather than only target labels when available;
- distinguish Prefill, Decode, TTFT, memory, and Swap visually;
- annotate the one inflection or comparison the presenter should discuss;
- avoid ranking incompatible community metrics in one sorted chart.

## Scene review

For every scene and interactive state, inspect:

- title/body clipping and viewport overflow;
- text overlap, especially footnotes and navigation controls;
- Chinese glyph fallback and tiny labels;
- media load status, aspect ratio, crop, and resolution;
- contrast on screenshots and charts;
- visible source/translation identity;
- whether empty panels should contain evidence or be removed;
- whether the image and headline tell the same story.

After any scene insertion or reorder, rerender all scenes. Old numbered screenshots can otherwise mask a new-order bug.
