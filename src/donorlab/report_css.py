"""Stylesheet for the one-file briefing. System fonts only; no external requests."""

CSS = """
:root {
  color-scheme: light dark;
  --bg: #faf8f4; --surface: #ffffff; --surface-2: #f3efe7; --text: #1a2238; --muted: #566077;
  --grid: #e4dfd4; --border: #ddd6c8; --rule: #c9c2b2; --accent-text: #8f5400; --accent: #fca311;
  --focus: #14213d;
  --c1: #14213d; --c2: #c97700; --c3: #1f7a74; --c4: #7a8299; --heat: #14213d; --on-heat: #ffffff;
  --warn-bg: #fff1d6; --warn-border: #e0a21a; --warn-text: #4d3000;
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  --sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0e1424; --surface: #152038; --surface-2: #1b2846; --text: #e8edf7; --muted: #a2aec8;
    --grid: #2a3756; --border: #2c3a5c; --rule: #3b4a70; --accent-text: #fcb84a; --accent: #fca311;
    --focus: #fcb84a;
    --c1: #8fb0ff; --c2: #fca311; --c3: #4fd1c5; --c4: #8b97b3; --heat: #fca311; --on-heat: #14213d;
    --warn-bg: #3a2a08; --warn-border: #b07a10; --warn-text: #ffe3a8;
  }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; background: var(--bg); color: var(--text); font: 16px/1.6 var(--sans);
  font-variant-numeric: tabular-nums;
}
a { color: var(--accent-text); text-underline-offset: 3px; }
a:focus-visible, summary:focus-visible, [tabindex="0"]:focus-visible {
  outline: 3px solid var(--focus); outline-offset: 2px; border-radius: 2px;
}
.skip { position: absolute; left: 12px; top: -80px; z-index: 10; background: var(--surface); color: var(--text);
  padding: 10px 14px; border: 2px solid var(--focus); font-weight: 600; }
.skip:focus { top: 12px; }
.wrap { max-width: 1360px; margin: 0 auto; padding: 0 20px; }
.banner {
  background: var(--warn-bg); color: var(--warn-text); border-bottom: 2px solid var(--warn-border);
  font-size: 14.5px; line-height: 1.45; padding: 10px 0;
}
.banner strong { letter-spacing: .06em; }
.masthead { padding: 36px 0 8px; }
.brand { display: flex; align-items: center; gap: 12px; font-weight: 650; letter-spacing: .01em; }
.brand svg { width: 30px; height: 30px; flex: none; }
.kicker { color: var(--muted); font-size: 14.5px; margin: 6px 0 0; }
h1, h2, h3 { font-family: var(--serif); line-height: 1.2; font-weight: 600; text-wrap: balance; }
h1 { font-size: clamp(28px, 4.6vw, 46px); margin: 28px 0 14px; letter-spacing: -.01em; max-width: 30ch; }
h2 { font-size: 27px; margin: 0 0 10px; }
h3 { font-size: 19px; margin: 28px 0 8px; }
.lede { font-size: 19px; color: var(--muted); max-width: 62ch; margin: 0 0 8px; text-wrap: pretty; }

/* Page frame: section index on the left from 1280px, one column below. */
.layout { display: block; margin-top: 24px; }
.index { margin: 0 0 8px; }
.index ol { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 0 4px; }
.index a { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 10px 0 0;
  color: var(--text); font-size: 15px; text-decoration: none; }
.index a:hover { text-decoration: underline; text-underline-offset: 4px; }
.index .n { font-family: var(--mono); font-size: 14px; color: var(--muted); }
.index-title { margin: 0; font-size: 14px; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
@media (pointer: fine) { .index a { min-height: 32px; } }
@media (min-width: 1280px) {
  .layout { display: grid; grid-template-columns: 200px minmax(0, 1fr); column-gap: 56px; }
  .index { position: sticky; top: 24px; align-self: start; margin: 0; padding-top: 14px;
    border-top: 2px solid var(--text); }
  .index ol { display: block; margin-top: 6px; }
  .index li { border-bottom: 1px solid var(--border); }
  .index a { display: flex; width: 100%; padding: 0; }
  main { max-width: 1040px; }
}
@media (min-width: 1280px) and (max-height: 520px) { .index { position: static; } }

section { padding: 36px 0 8px; border-top: 1px solid var(--rule); margin-top: 32px; scroll-margin-top: 12px; }
section > p, section li { max-width: 70ch; text-wrap: pretty; }

/* Headline figures: a ruled list, number first. */
.figures { list-style: none; margin: 0 0 4px; padding: 0; border-top: 2px solid var(--text);
  display: grid; grid-template-columns: 1fr; column-gap: 40px; }
.figures li { display: grid; grid-template-columns: 10rem 1fr; column-gap: 16px;
  align-items: baseline; padding: 12px 0; border-bottom: 1px solid var(--rule); max-width: none; }
.figures .v { font: 600 30px/1.1 var(--serif); letter-spacing: -.01em; text-align: left; white-space: nowrap; }
.figures .l { font-size: 15px; color: var(--muted); line-height: 1.4; }
@media (min-width: 900px) { .figures { grid-template-columns: 1fr 1fr; } }
@media (max-width: 420px) {
  .figures li { grid-template-columns: 1fr; row-gap: 2px; }
}

/* Figures: chart on the left, notes beside it from 1100px; pairs sit side by side. */
.fig { margin: 16px 0 24px; }
.fig figcaption { font-size: 14.5px; color: var(--muted); margin: 8px 0 0; max-width: 70ch; text-wrap: pretty; }
.fig-main { min-width: 0; max-width: 820px; }
.pair { display: block; }
.pair > div > h3:first-child { margin-top: 12px; }
.legend { list-style: none; margin: 0 0 6px; padding: 0; display: flex; flex-wrap: wrap; gap: 4px 18px;
  font-size: 14.5px; }
.legend li { display: inline-flex; align-items: center; gap: 7px; max-width: none; }
.legend .sw { width: 14px; height: 14px; border-radius: 0; flex: none; }
.legend .sw.c1 { background-color: var(--c1); } .legend .sw.c2 { background-color: var(--c2); }
.legend .sw.c3 { background-color: var(--c3); } .legend .sw.c4 { background-color: var(--c4); }
.legend .sw.h2 { background-image: repeating-linear-gradient(135deg, transparent 0 2.5px, var(--surface) 2.5px 4px); }
.legend .sw.h3 { background-image: repeating-linear-gradient(0deg, transparent 0 2.5px, var(--surface) 2.5px 4px); }
.sw-line { width: 30px; height: 12px; flex: none; overflow: visible; fill: none; }
.sw-line.c1 { fill: var(--c1); } .sw-line.c2 { fill: var(--c2); } .sw-line.c3 { fill: var(--c3); }
.sw-line.c1s { stroke: var(--c1); } .sw-line.c2s { stroke: var(--c2); } .sw-line.c3s { stroke: var(--c3); }
.sw-line.c4s { stroke: var(--c4); }
.chart-wrap { overflow-x: auto; margin: 6px 0; border-top: 1px solid var(--rule); border-bottom: 1px solid var(--rule);
  padding: 8px 0 4px; }
.chart { display: block; width: 100%; height: auto; font-family: var(--sans); }
.chart .tick { font-size: 13px; fill: var(--muted); }
.chart .muted { fill: var(--muted); }
.chart .vlabel { font-size: 13px; fill: var(--text); font-weight: 600; }
.chart .grid { stroke: var(--grid); stroke-width: 1; }
.chart .axis, .chart .diag { stroke: var(--c4); stroke-width: 1; }
.chart .diag { stroke-dasharray: 4 4; }
.chart .hatch { stroke: var(--surface); fill: none; }
.chart .c1 { fill: var(--c1); } .chart .c2 { fill: var(--c2); } .chart .c3 { fill: var(--c3); } .chart .c4 { fill: var(--c4); }
.chart .line { stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }
.chart .c1s { stroke: var(--c1); } .chart .c2s { stroke: var(--c2); } .chart .c3s { stroke: var(--c3); } .chart .c4s { stroke: var(--c4); }
.chart .heat { fill: var(--heat); }
.chart .cell { font-size: 14px; font-weight: 600; }
.chart .hl { fill: var(--text); } .chart .hh { fill: var(--on-heat); }
details.data { margin: 6px 0 0; }
details.data summary { cursor: pointer; font-size: 14.5px; color: var(--accent-text); min-height: 32px;
  display: flex; align-items: center; width: fit-content; }
details.data[open] summary { margin-bottom: 4px; }
@media (pointer: coarse) { details.data summary { min-height: 44px; } }
@media (min-width: 1100px) {
  .fig.side { display: grid; grid-template-columns: minmax(0, 760px) minmax(220px, 1fr); column-gap: 32px;
    align-items: start; }
  .fig.side figcaption { margin-top: 14px; }
  .pair { display: grid; grid-template-columns: 1fr 1fr; column-gap: 32px; align-items: start; }
  .pair .fig-main { max-width: none; }
}

/* Tables: hairline rules, captions, a labelled scroll region on narrow screens. */
.table-wrap { overflow-x: auto; margin: 12px 0 20px; }
table { width: 100%; border-collapse: collapse; font-size: 15px; }
caption { text-align: left; font-weight: 600; font-size: 15px; padding: 0 0 6px; color: var(--text); }
th, td { text-align: right; padding: 9px 12px; border-bottom: 1px solid var(--border); vertical-align: top; }
th:first-child, td:first-child { text-align: left; padding-left: 0; }
th:last-child, td:last-child { padding-right: 0; }
thead th { font-size: 14px; color: var(--muted); font-weight: 600; border-top: 2px solid var(--text);
  border-bottom: 1px solid var(--text); vertical-align: bottom; line-height: 1.3; }
tbody th { font-weight: 600; color: var(--text); font-size: 15px; }
tr:last-child td, tr:last-child th { border-bottom: 1px solid var(--text); }
td.text, th.text { text-align: left; }
td:not(.text) { white-space: nowrap; }
tbody th:first-child { min-width: 7.5em; }
.narrow-only { display: none; }
@media screen and (max-width: 720px) { .narrow-only { display: block; } }
table.stack td:nth-child(2) { min-width: 11.5em; }
table.sticky th:first-child, table.sticky td:first-child { position: sticky; left: 0; background: var(--bg); z-index: 1; }
.id { font-family: var(--mono); font-size: 14px; color: var(--muted); }
.ci { display: block; font-family: var(--mono); font-size: 14px; color: var(--muted); }
.chosen { display: block; font-size: 14px; font-weight: 600; color: var(--accent-text); }
.note { font-size: 14.5px; color: var(--muted); margin: 4px 0 16px; max-width: 70ch; }
.callout { border-left: 4px solid var(--accent); padding: 4px 0 4px 16px; margin: 20px 0; }
.callout.warn { background: var(--warn-bg); color: var(--warn-text); border: 1px solid var(--warn-border);
  border-left: 4px solid var(--warn-border); padding: 10px 16px; }
.callout p { margin: 6px 0; max-width: 70ch; }
ol.actions { padding-left: 1.2em; } ol.actions li { margin: 0 0 12px; }
ol.actions strong { font-family: var(--serif); font-size: 17px; font-weight: 600; }
code, pre { font-family: var(--mono); font-size: 14px; }
pre { background: var(--surface); border: 1px solid var(--border); padding: 12px 14px; overflow-x: auto; }
footer { margin: 48px 0 56px; padding-top: 20px; border-top: 1px solid var(--rule); color: var(--muted); font-size: 14px; }
footer p { max-width: 70ch; }

/* Stacked rows for the call list on narrow screens. */
@media screen and (max-width: 720px) {
  table.stack, table.stack tbody, table.stack tr, table.stack td { display: block; }
  table.stack thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  table.stack tr { padding: 12px 0; border-bottom: 1px solid var(--text); }
  table.stack td { border: 0; padding: 3px 0; text-align: left; display: grid;
    grid-template-columns: 9.5em 1fr; column-gap: 12px; }
  table.stack td::before { content: attr(data-label); color: var(--muted); font-size: 14px; }
  table.stack td:first-child, table.stack td:last-child { padding-left: 0; padding-right: 0; }
  table.stack caption { display: block; }
}
@media screen and (max-width: 560px) {
  body { font-size: 16px; } .masthead { padding-top: 24px; } h2 { font-size: 24px; }
  th, td { padding: 8px 9px; }
  table.stack td { grid-template-columns: 8em 1fr; }
}
@media print {
  :root { color-scheme: light; --bg: #fff; --surface: #fff; --surface-2: #f3f3f3; --text: #111; --muted: #444;
    --grid: #ddd; --border: #ccc; --rule: #999; --c1: #14213d; --c2: #b36b00; --c3: #1f7a74; --heat: #14213d;
    --on-heat: #fff; --accent-text: #6b3f00; --warn-bg: #fff4dc; --warn-text: #3a2400; }
  body { font-size: 11pt; } .index, .skip { display: none; }
  .wrap { max-width: none; padding: 0; }
  .layout { display: block; } main { max-width: none; }
  section { break-inside: auto; padding-top: 18px; margin-top: 16px; }
  h2, h3, caption { break-after: avoid; }
  figure, .fig, .callout, tr, .figures li { break-inside: avoid; }
  .table-wrap { overflow: visible; break-inside: avoid; }
  thead { display: table-header-group; }
  .chart-wrap { overflow: visible; } .chart { min-width: 0 !important; }
  .fig.side, .pair { display: block; } .fig-main { max-width: 150mm; }
  details.data { display: none; }
  table.sticky th:first-child, table.sticky td:first-child { position: static; }
  .chart .heat, .chart .hatch, .legend .sw, .banner { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  a { color: inherit; text-decoration: none; }
}
@media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }
"""

# Just the chart rules, for showing charts inside a notebook (light colours, no page styles).
CHART_CSS = "\n".join(line for line in CSS.splitlines() if line.startswith(".chart "))
CHART_VARS = (
    "--text:#1a2238;--surface:#ffffff;--muted:#566077;--grid:#e4dfd4;--c1:#14213d;--c2:#c97700;--c3:#1f7a74;"
    "--c4:#7a8299;--heat:#14213d;--on-heat:#ffffff"
)
