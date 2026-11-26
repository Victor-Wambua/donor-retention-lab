"""Stylesheet for the one-file briefing. System fonts only; no external requests."""

CSS = """
:root {
  color-scheme: light dark;
  --bg: #faf8f4; --surface: #ffffff; --surface-2: #f3efe7; --text: #1a2238; --muted: #566077;
  --grid: #e4dfd4; --border: #ddd6c8; --accent-text: #8f5400; --accent: #fca311;
  --c1: #14213d; --c2: #c97700; --c3: #1f7a74; --c4: #7a8299; --heat: #14213d; --on-heat: #ffffff;
  --warn-bg: #fff1d6; --warn-border: #e0a21a; --warn-text: #4d3000;
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  --sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0e1424; --surface: #152038; --surface-2: #1b2846; --text: #e8edf7; --muted: #a2aec8;
    --grid: #2a3756; --border: #2c3a5c; --accent-text: #fcb84a; --accent: #fca311;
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
a:focus-visible, summary:focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; border-radius: 3px; }
.wrap { max-width: 920px; margin: 0 auto; padding: 0 16px; }
.banner {
  background: var(--warn-bg); color: var(--warn-text); border-bottom: 2px solid var(--warn-border);
  font-size: 14px; line-height: 1.45; padding: 10px 0;
}
.banner strong { letter-spacing: .06em; }
.masthead { padding: 40px 0 8px; }
.brand { display: flex; align-items: center; gap: 12px; font-weight: 650; letter-spacing: .01em; }
.brand svg { width: 34px; height: 34px; flex: none; }
.kicker { color: var(--muted); font-size: 14px; margin: 4px 0 0; }
h1, h2, h3 { font-family: var(--serif); line-height: 1.2; font-weight: 600; text-wrap: balance; }
h1 { font-size: clamp(28px, 5vw, 44px); margin: 28px 0 12px; letter-spacing: -.01em; }
h2 { font-size: 26px; margin: 0 0 8px; }
h3 { font-size: 19px; margin: 24px 0 8px; }
.lede { font-size: 19px; color: var(--muted); max-width: 66ch; margin: 0 0 8px; text-wrap: pretty; }
nav.toc { margin: 20px 0 0; display: flex; flex-wrap: wrap; gap: 6px 18px; font-size: 14px; }
section { padding: 36px 0 8px; border-top: 1px solid var(--border); margin-top: 32px; }
section > p, section li { max-width: 72ch; text-wrap: pretty; }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 12px; margin: 28px 0 4px; }
.kpi { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px 16px 14px; }
.kpi .v { font: 600 30px/1.1 var(--serif); letter-spacing: -.01em; }
.kpi .l { font-size: 13px; color: var(--muted); margin-top: 6px; line-height: 1.4; }
.card { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin: 16px 0; }
.chart-wrap { overflow-x: auto; margin: 12px 0; background: var(--surface); border: 1px solid var(--border);
  border-radius: 10px; padding: 8px 8px 4px; }
.chart { display: block; width: 100%; min-width: 560px; height: auto; font-family: var(--sans); }
.chart .tick { font-size: 12.5px; fill: var(--muted); }
.chart .muted { fill: var(--muted); }
.chart .vlabel { font-size: 11.5px; fill: var(--text); font-weight: 600; }
.chart .grid { stroke: var(--grid); stroke-width: 1; }
.chart .axis, .chart .diag { stroke: var(--c4); stroke-width: 1; }
.chart .diag { stroke-dasharray: 4 4; }
.chart .c1 { fill: var(--c1); } .chart .c2 { fill: var(--c2); } .chart .c3 { fill: var(--c3); } .chart .c4 { fill: var(--c4); }
.chart .line { stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }
.chart .c1s { stroke: var(--c1); } .chart .c2s { stroke: var(--c2); } .chart .c3s { stroke: var(--c3); } .chart .c4s { stroke: var(--c4); }
.chart .dashed { stroke-dasharray: 6 4; }
.chart .heat { fill: var(--heat); }
.chart .cell { font-size: 13px; font-weight: 600; }
.chart .hl { fill: var(--text); } .chart .hh { fill: var(--on-heat); }
.caption { font-size: 14px; color: var(--muted); margin: 4px 0 16px; max-width: 72ch; }
table { width: 100%; border-collapse: collapse; font-size: 14.5px; margin: 12px 0; }
.table-wrap { overflow-x: auto; background: var(--surface); border: 1px solid var(--border); border-radius: 10px; }
th, td { text-align: right; padding: 9px 12px; border-bottom: 1px solid var(--border); vertical-align: top; }
th:first-child, td:first-child { text-align: left; }
th { font-size: 12.5px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); font-weight: 600;
  background: var(--surface-2); white-space: nowrap; }
tr:last-child td { border-bottom: 0; }
td.text, th.text { text-align: left; }
.tag { display: inline-block; font-size: 12px; padding: 1px 8px; border-radius: 99px; background: var(--surface-2);
  border: 1px solid var(--border); color: var(--muted); }
.callout { border-left: 4px solid var(--accent); background: var(--surface); border-radius: 0 10px 10px 0;
  padding: 12px 16px; margin: 16px 0; border-top: 1px solid var(--border); border-right: 1px solid var(--border);
  border-bottom: 1px solid var(--border); }
.callout.warn { background: var(--warn-bg); color: var(--warn-text); border-color: var(--warn-border); }
.callout p { margin: 4px 0; max-width: 72ch; }
ol.actions { padding-left: 1.2em; } ol.actions li { margin: 0 0 12px; }
ol.actions strong { font-family: var(--serif); font-size: 17px; font-weight: 600; }
.grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; }
code, pre { font-family: var(--mono); font-size: 13.5px; }
pre { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; overflow-x: auto; }
footer { margin: 48px 0 56px; padding-top: 20px; border-top: 1px solid var(--border); color: var(--muted); font-size: 13.5px; }
@media (max-width: 560px) {
  body { font-size: 15.5px; } .masthead { padding-top: 28px; } h2 { font-size: 23px; }
  th, td { padding: 8px 9px; }
}
@media print {
  :root { color-scheme: light; --bg: #fff; --surface: #fff; --surface-2: #f3f3f3; --text: #111; --muted: #444;
    --grid: #ddd; --border: #ccc; --c1: #14213d; --c2: #b36b00; --c3: #1f7a74; --heat: #14213d; --on-heat: #fff;
    --accent-text: #6b3f00; --warn-bg: #fff4dc; --warn-text: #3a2400; }
  body { font-size: 11pt; } nav.toc { display: none; }
  .wrap { max-width: none; padding: 0; }
  section { break-inside: auto; padding-top: 18px; margin-top: 16px; }
  h2, h3 { break-after: avoid; }
  .chart-wrap, .card, .kpi, .callout, table, tr { break-inside: avoid; }
  .chart-wrap { overflow: visible; } .chart { min-width: 0; }
  .chart .heat, .banner { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  a { color: inherit; text-decoration: none; }
}
@media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }
"""

# Just the chart rules, for showing charts inside a notebook (light colours, no page styles).
CHART_CSS = "\n".join(line for line in CSS.splitlines() if line.startswith(".chart "))
CHART_VARS = (
    "--text:#1a2238;--muted:#566077;--grid:#e4dfd4;--c1:#14213d;--c2:#c97700;--c3:#1f7a74;"
    "--c4:#7a8299;--heat:#14213d;--on-heat:#ffffff"
)
