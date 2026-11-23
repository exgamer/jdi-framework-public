# Finding tags (visual check of screens)

Levels, chain order — `approaches/process/review-tags.md`; found by `look.py` (`look.md`), judged by the reviewer on the screenshots: a finding the task did not bring (the same on the base) — «inherited». Low text contrast — tag `contrast-below-aa` of the design module (slot `design.tags`). The accessibility tags here (`control-name-missing`, `img-alt-missing`, `target-too-small`, `html-lang-missing`, `axe-violation`) are mechanical signals: a confirmed WCAG violation goes into the result under the tag of the reviewed thing with its catalog's level — code `a11y-violation` (direction's catalog), a built screen or a mockup `a11y-not-designed` (slot `design.tags`).

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `console-error` | [WARNING] | `console.error` or an uncaught error on a screen of the task | `look.md#findings` |
| `failed-request` | [WARNING] | A request answered 4xx/5xx or failed on the network | `look.md#findings` |
| `duplicate-request` | [WARNING] | The same fetch/XHR twice or more for one page or step | `look.md#findings` |
| `horizontal-scroll` | [WARNING] | The page is wider than the window at a width the project supports | `look.md#findings` |
| `broken-image` | [WARNING] | A loaded image with no pixels (a wrong or missing source) | `look.md#findings` |
| `off-screen` | [WARNING] | A visible element past the right edge, not in a scrolling box | `look.md#findings` |
| `clipped-text` | [INFO] | Text cut by `overflow: hidden` without an ellipsis | `look.md#findings` |
| `control-name-missing` | [ERROR] | A link, button, field or ARIA control with no accessible name; a placeholder only | `look.md#findings` |
| `img-alt-missing` | [WARNING] | A visible image without `alt` and not marked decorative | `look.md#findings` |
| `target-too-small` | [WARNING] | A target under 24×24 px whose 24 px circle touches another target or another small one's circle (WCAG 2.5.8) | `look.md#findings` |
| `html-lang-missing` | [WARNING] | `<html>` without `lang` | `look.md#findings` |
| `axe-violation` | [WARNING] | An axe-core WCAG A/AA rule failed on a screen of the task | `look.md#findings` |
| `step-failed` | [WARNING] | A scenario step did not run: the element is missing, hidden or not unique | `look.md#findings` |
