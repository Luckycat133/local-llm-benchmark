# Direct demos and speaker materials

## Direct demo links

If a scene offers “打开成品”, the link must open the actual finished artifact.

Vite and similar builds often use absolute `/assets/` URLs that fail under `file://`. Use one of these approaches:

1. serve the artifact from a stable local HTTP server and link to the URL;
2. rewrite build paths to relative paths;
3. generate a standalone HTML file with local CSS/JS inlined.

Test desktop and mobile layouts, navigation back to the deck, browser console errors, and every version tab. A localhost URL or existing `index.html` is not proof that the page loaded correctly.

Keep original build output and the standalone/demo copy separate so the presentation layer does not mutate evaluation evidence.

## Cue sheet

Use one heading per scene with:

- `讨论`: what the presenter should explain;
- `必说`: the one or two numbers/conclusions that cannot be omitted;
- `转场`: how the next scene follows.

The cue sheet is concise and is not shown inside the deck.

## Full script

Keep a natural spoken script when the user wants rehearsal help. It should follow the same order and use the same numbers as the deck, but it should not sound like reading labels aloud. Explain why the number matters and connect it to the next decision.

After reordering:

- update scene headings in both files;
- compare counts with the deck;
- search project documentation for stale page counts;
- verify demo links and source references still point to the intended scene.
