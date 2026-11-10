# Scientific Chart Label Collision Avoidance Guide

When plotting multi-series benchmarks (e.g., comparing 4 quantization levels across multiple context lengths 8K, 16K, 32K, 64K), closely-spaced points at identical X coordinates produce visual text collisions if annotated naively.

## 1. Core Principles

1. **Never Naively Stack Vertically at Shared X**:
   - Setting `xytext=(x, y + offset)` with identical `x` across 4 series causes text boxes to collide horizontally and vertically when Y values are close (e.g. within 5% of axis span).
   - In addition, placing the text box directly over `(x, y)` hides the marker symbol (critical for distinguishing verified vs unverified runs).

2. **Staggered Ladder Layout with Leader Lines**:
   - Sort data points at each tick $x$ by metric value: $p_0 \le p_1 \le p_2 \le p_3$.
   - Enforce a minimum vertical safety gap: $\Delta y \ge \text{span} \times 0.075$.
   - **Pre-boundary & Mid-points (e.g., 8K, 16K, 32K)**:
     - Shift labels to the right of the tick: $x_{text} = x \times 2^{0.09}$, horizontal alignment `ha='left'`.
     - Draw curved leader lines connecting the annotation box to the marker dot:
       ```python
       arrowprops={'arrowstyle': '->', 'color': color, 'linewidth': 0.85, 'alpha': 0.6,
                   'connectionstyle': 'arc3,rad=0.05'}
       ```
   - **Post-boundary Endpoints (e.g., 64K)**:
     - Shift labels to the left of the tick: $x_{text} = x \times 2^{-0.09}$, horizontal alignment `ha='right'`.
     - Draw reverse curved leader lines:
       ```python
       arrowprops={'arrowstyle': '->', 'color': color, 'linewidth': 0.85, 'alpha': 0.6,
                   'connectionstyle': 'arc3,rad=-0.05'}
       ```

3. **Explicit Log-Axis Margin Expansion**:
   - Matplotlib's default `xlim` snaps tightly to the minimum and maximum data points (`[8192, 65536]`).
   - Explicitly expand margins to prevent edge labels from clipping against spines or outside canvas bounds:
     ```python
     ax.set_xlim(7000, 78000)
     ax.set_xticks([8192, 16384, 32768, 65536], ['8K', '16K', '32K', '64K'])
     ```

4. **Font Stack Binding**:
   - Prevent glyph tofu or fallback warnings on macOS:
     ```python
     plt.rcParams['font.sans-serif'] = ['PingFang SC', 'Heiti SC', 'Arial Unicode MS', 'sans-serif']
     plt.rcParams['axes.unicode_minus'] = False
     ```

5. **Visual Audit Prior to Publishing**:
   - Always run an image inspection check (e.g. read image pixels / inspect with vision tools) before committing or publishing charts.
