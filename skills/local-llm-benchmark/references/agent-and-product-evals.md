# Agent and product evaluations

## Coding Agent task bank

A compact engineering set should cover different failure modes rather than five variants of code generation:

1. repair a failing boundary or regression test;
2. add an endpoint while preserving an interface contract and tests;
3. trace a bug across configuration, model/domain, and service layers;
4. repair a security flaw such as SQL injection and prove the fix;
5. make a larger cross-file repository change while ignoring substantial irrelevant context.

Each task needs a clean isolated workspace, a one-source task file, deterministic fixtures, and an independent scorer. The Agent may read, edit, search, and run commands when those tools are part of the intended product experience. Do not repair the task manually for the model.

Record:

- success from the independent tests, not the Agent's final message;
- wall time, turns, input/output tokens, tool calls, failed tool results, retries, and final diff;
- client/runtime/model versions and reasoning setting;
- interruptions or approval delays separately from correctness.

If the task completes after a previous harness timeout, preserve both attempts and use the uninterrupted scored run as the success result. Do not convert the timeout into a model failure.

## Frontend or artifact tasks

Use a small set of one-sentence prompts that exercise different strengths, for example:

- a visually demanding animated scene;
- a polished product landing page;
- a dense interactive dashboard.

Keep the starter, tools, effort setting, and acceptance procedure consistent. Test the produced artifact independently:

- build succeeds from a clean dependency install;
- required interactions work;
- desktop and mobile screenshots render correctly;
- browser console errors are captured;
- visual quality is scored before revealing the model when feasible.

Separate three judgments:

1. **Process evidence**: the recorded Agent run is complete and attributable.
2. **Functional result**: deterministic checks pass.
3. **Visual result**: the finished artifact is clear, usable, and polished.

An automated 100% can still miss a visible runtime bug. Conversely, an incomplete recording does not erase a finished artifact; preserve the artifact while labeling process evidence accurately.
