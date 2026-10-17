# Story architecture and writing

## A practical benchmark story

Adapt this sequence to the material rather than treating it as a fixed page count:

1. **Hook and answer**: what the machine/model achieved and the most surprising limit.
2. **Why this matters**: privacy, offline use, control, open-weight portability, or cost at the user's actual workload.
3. **How it was deployed**: exact model, quantization, download/merge/import path, and the real pitfall encountered.
4. **How it was tested**: the few questions the test is designed to answer.
5. **Local performance**: load, Prefill, TTFT, Decode, memory/Swap, and real-input boundary.
6. **Wider context**: community devices/backends, then acceleration features and why gains differ.
7. **Ability**: coding Agent tasks, product/artifact outputs, and independent scoring.
8. **Economics**: API tokens, electricity, device cost, and utilization.
9. **Meaning and choice**: ecosystem/industry implications and when to use local, cloud, or hybrid.
10. **Final answer**: three conclusions the viewer can repeat.

## What a useful scene contains

Each scene should answer:

- What is the claim?
- What evidence can the viewer see?
- What does that evidence change about the decision?

“Context gets slower” is too vague. A useful scene shows the curve, defines Prefill/Decode/TTFT, and identifies where waiting becomes noticeable.

“Agent 5/5” is incomplete. List the tasks—regression repair, endpoint contract, cross-file tracing, security repair, and large repository change—and explain that together they test diagnosis, editing, tool use, and verification.

## Headline style

Prefer declarative, specific Chinese:

- “256K 还能生成，但首字等待超过 100 分钟。”
- “五道工程题全过，0731 总耗时减少约三成。”
- “Mac 装得下；多卡 CUDA 把单路速度拉到另一区间。”

Avoid repeating the same rhetorical construction across scenes. Vary between a finding, question, comparison, or decision.

## Density

One scene should have one dominant idea, but not one lonely sentence. Add the two or three numbers, labels, or examples needed for a presenter to explain it without opening another document.

Move detailed caveats, derivations, and source links into notes/source maps unless they materially change the interpretation.
