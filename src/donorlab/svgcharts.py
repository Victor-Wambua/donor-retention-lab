"""Tiny dependency-free SVG chart helpers.

Output is inline SVG that takes its colours from CSS custom properties, so the same chart
follows light mode, dark mode and print without being re-rendered. Series colours come from the
classes ``c1``..``c3`` (see ``report.CSS``). Every chart carries a title and description for
screen readers.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from html import escape

W = 640


def _svg(h: int, title: str, desc: str, body: str, width: int = W) -> str:
    return (
        f'<svg class="chart" viewBox="0 0 {width} {h}" role="img" '
        f'aria-label="{escape(title)}" xmlns="http://www.w3.org/2000/svg">'
        f"<title>{escape(title)}</title><desc>{escape(desc)}</desc>{body}</svg>"
    )


def _nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    exp = math.floor(math.log10(v))
    base = v / 10**exp
    for nice in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if base <= nice:
            return nice * 10**exp
    return 10 * 10**exp


def _y_axis(
    x0: float, x1: float, y_of: Callable[[float], float], ticks: Sequence[float], fmt
) -> str:
    out = []
    for t in ticks:
        y = y_of(t)
        out.append(f'<line class="grid" x1="{x0}" x2="{x1}" y1="{y:.1f}" y2="{y:.1f}"/>')
        out.append(
            f'<text class="tick" x="{x0 - 8}" y="{y + 4:.1f}" text-anchor="end">{escape(fmt(t))}</text>'
        )
    return "".join(out)


def grouped_bars(
    categories: Sequence[str],
    series: dict[str, Sequence[float | None]],
    *,
    title: str,
    desc: str,
    fmt: Callable[[float], str] = lambda v: f"{v:.0%}",
    y_max: float | None = None,
    show_values: bool = True,
) -> str:
    h, left, right, top, bottom = 300, 48, 12, 28, 40
    ymax = y_max or _nice_max(max(v for s in series.values() for v in s if v is not None))
    plot_w, plot_h = W - left - right, h - top - bottom

    def y_of(v: float) -> float:
        return top + plot_h * (1 - v / ymax)

    body = [_y_axis(left, W - right, y_of, [ymax * i / 4 for i in range(5)], fmt)]
    n_s = len(series)
    group_w = plot_w / len(categories)
    bar_w = min(34, group_w * 0.8 / n_s)
    for ci, cat in enumerate(categories):
        gx = left + group_w * ci + (group_w - bar_w * n_s) / 2
        for si, (name, vals) in enumerate(series.items()):
            v = vals[ci]
            if v is None:
                continue
            x = gx + si * bar_w
            body.append(
                f'<rect class="c{si + 1}" x="{x:.1f}" y="{y_of(v):.1f}" width="{bar_w - 2:.1f}" '
                f'height="{top + plot_h - y_of(v):.1f}" rx="2"><title>{escape(name)} {escape(cat)}: '
                f"{escape(fmt(v))}</title></rect>"
            )
            if show_values:
                body.append(
                    f'<text class="vlabel" x="{x + (bar_w - 2) / 2:.1f}" y="{y_of(v) - 5:.1f}" '
                    f'text-anchor="middle">{escape(fmt(v))}</text>'
                )
        body.append(
            f'<text class="tick" x="{left + group_w * (ci + 0.5):.1f}" y="{h - 14}" '
            f'text-anchor="middle">{escape(str(cat))}</text>'
        )
    body.append(legend(list(series), W - right, 12))
    return _svg(h, title, desc, "".join(body))


def legend(names: Sequence[str], x_right: float, y: float) -> str:
    """Right-aligned legend swatches (class c1..)."""
    out = []
    x = x_right
    for i, name in reversed(list(enumerate(names))):
        w = 7.2 * len(name) + 22
        x -= w
        out.append(
            f'<rect class="c{i + 1}" x="{x:.1f}" y="{y - 9}" width="10" height="10" rx="2"/>'
            f'<text class="tick" x="{x + 15:.1f}" y="{y}">{escape(name)}</text>'
        )
    return "".join(out)


def column_chart(
    labels: Sequence[str],
    values: Sequence[float],
    *,
    title: str,
    desc: str,
    fmt: Callable[[float], str] = lambda v: f"{v:.0%}",
    highlight: set[int] | None = None,
    h: int = 220,
) -> str:
    left, right, top, bottom = 48, 12, 16, 32
    ymax = _nice_max(max(values))
    plot_w, plot_h = W - left - right, h - top - bottom

    def y_of(v: float) -> float:
        return top + plot_h * (1 - v / ymax)

    body = [_y_axis(left, W - right, y_of, [ymax * i / 4 for i in range(5)], fmt)]
    slot = plot_w / len(values)
    bw = slot * 0.66
    for i, (lab, v) in enumerate(zip(labels, values, strict=True)):
        x = left + slot * i + (slot - bw) / 2
        cls = "c2" if highlight and i in highlight else "c1"
        body.append(
            f'<rect class="{cls}" x="{x:.1f}" y="{y_of(v):.1f}" width="{bw:.1f}" '
            f'height="{top + plot_h - y_of(v):.1f}" rx="2"><title>{escape(lab)}: {escape(fmt(v))}</title></rect>'
        )
        body.append(
            f'<text class="tick" x="{x + bw / 2:.1f}" y="{h - 10}" text-anchor="middle">{escape(lab)}</text>'
        )
    return _svg(h, title, desc, "".join(body))


def heatmap(
    row_labels: Sequence[str],
    col_labels: Sequence[str],
    values: Sequence[Sequence[float | None]],
    *,
    title: str,
    desc: str,
    row_notes: Sequence[str] | None = None,
) -> str:
    cell_w, cell_h, left, top = 74, 38, 78, 46
    note_w = 70 if row_notes else 0
    width = left + cell_w * len(col_labels) + note_w + 10
    h = top + cell_h * len(row_labels) + 12
    body = []
    for j, c in enumerate(col_labels):
        body.append(
            f'<text class="tick" x="{left + cell_w * j + cell_w / 2}" y="{top - 12}" text-anchor="middle">{escape(c)}</text>'
        )
    body.append(f'<text class="tick muted" x="{left}" y="14">Years since first gift</text>')
    for i, r in enumerate(row_labels):
        y = top + cell_h * i
        body.append(
            f'<text class="tick" x="{left - 10}" y="{y + cell_h / 2 + 4}" text-anchor="end">{escape(r)}</text>'
        )
        if row_notes:
            body.append(
                f'<text class="tick muted" x="{left + cell_w * len(col_labels) + 12}" y="{y + cell_h / 2 + 4}">{escape(row_notes[i])}</text>'
            )
        for j, v in enumerate(values[i]):
            if v is None:
                continue
            x = left + cell_w * j
            op = 0.10 + 0.90 * min(1.0, v)
            txt = "hh" if op >= 0.55 else "hl"
            body.append(
                f'<rect class="heat" x="{x + 1}" y="{y + 1}" width="{cell_w - 2}" height="{cell_h - 2}" '
                f'rx="3" fill-opacity="{op:.2f}"><title>{escape(r)} cohort, year {escape(col_labels[j])}: {v:.0%}</title></rect>'
                f'<text class="cell {txt}" x="{x + cell_w / 2}" y="{y + cell_h / 2 + 4}" text-anchor="middle">{v:.0%}</text>'
            )
    return _svg(h, title, desc, "".join(body), width=width)


def line_chart(
    series: dict[str, Sequence[tuple[float, float]]],
    *,
    title: str,
    desc: str,
    x_label: str,
    y_label: str,
    x_max: float,
    y_max: float = 1.0,
    x_fmt: Callable[[float], str] = lambda v: f"{v:g}",
    y_fmt: Callable[[float], str] = lambda v: f"{v:.0%}",
    step: bool = False,
    diagonal: str | None = None,
    dashed: set[str] | None = None,
    points: set[str] | None = None,
    h: int = 350,
    x_ticks: int = 5,
) -> str:
    left, right, top, bottom = 52, 26, 54, 48
    plot_w, plot_h = W - left - right, h - top - bottom

    def x_of(v: float) -> float:
        return left + plot_w * v / x_max

    def y_of(v: float) -> float:
        return top + plot_h * (1 - v / y_max)

    body = [_y_axis(left, W - right, y_of, [y_max * i / 4 for i in range(5)], y_fmt)]
    for i in range(x_ticks + 1):
        xv = x_max * i / x_ticks
        body.append(
            f'<text class="tick" x="{x_of(xv):.1f}" y="{h - 26}" text-anchor="middle">{escape(x_fmt(xv))}</text>'
        )
    body.append(
        f'<text class="tick muted" x="{left + plot_w / 2}" y="{h - 6}" text-anchor="middle">{escape(x_label)}</text>'
    )
    body.append(f'<text class="tick muted" x="{left}" y="40">{escape(y_label)}</text>')
    if diagonal:
        body.append(
            f'<line class="diag" x1="{x_of(0)}" y1="{y_of(0)}" x2="{x_of(x_max)}" y2="{y_of(y_max)}"/>'
            f'<text class="tick muted" x="{x_of(x_max) - 6}" y="{y_of(y_max * 0.07)}" text-anchor="end">{escape(diagonal)}</text>'
        )
    for si, (name, pts) in enumerate(series.items()):
        coords = []
        prev_y = None
        for x, y in pts:
            if step and prev_y is not None:
                coords.append(f"{x_of(x):.1f},{y_of(prev_y):.1f}")
            coords.append(f"{x_of(x):.1f},{y_of(y):.1f}")
            prev_y = y
        dash = " dashed" if dashed and name in dashed else ""
        body.append(
            f'<polyline class="line c{si + 1}s{dash}" fill="none" points="{" ".join(coords)}"/>'
        )
        if points and name in points:
            for x, y in pts:
                body.append(
                    f'<circle class="c{si + 1}" cx="{x_of(x):.1f}" cy="{y_of(y):.1f}" r="4"/>'
                )
    body.append(legend(list(series), W - right, 14))
    return _svg(h, title, desc, "".join(body))


def diverging_bars(
    labels: Sequence[str],
    values: Sequence[float],
    *,
    title: str,
    desc: str,
    pos_note: str,
    neg_note: str,
    fmt: Callable[[float], str] = lambda v: f"{v:+.2f}",
) -> str:
    row_h, left, right, top = 28, 270, 24, 30
    h = top + row_h * len(values) + 16
    vmax = _nice_max(max(abs(v) for v in values)) * 1.35
    zero = left + (W - left - right) / 2
    half = (W - left - right) / 2

    def x_of(v: float) -> float:
        return zero + half * v / vmax

    body = [
        f'<text class="tick muted" x="{zero + 6}" y="14">{escape(pos_note)} &#8594;</text>',
        f'<text class="tick muted" x="{zero - 6}" y="14" text-anchor="end">&#8592; {escape(neg_note)}</text>',
        f'<line class="axis" x1="{zero}" x2="{zero}" y1="{top - 4}" y2="{h - 10}"/>',
    ]
    for i, (lab, v) in enumerate(zip(labels, values, strict=True)):
        y = top + row_h * i
        x = min(zero, x_of(v))
        cls = "c2" if v > 0 else "c1"
        body.append(
            f'<text class="tick" x="{left - 10}" y="{y + 17}" text-anchor="end">{escape(lab)}</text>'
        )
        body.append(
            f'<rect class="{cls}" x="{x:.1f}" y="{y + 4}" width="{abs(x_of(v) - zero):.1f}" height="17" rx="2">'
            f"<title>{escape(lab)}: {escape(fmt(v))}</title></rect>"
        )
        tx = x_of(v) + (6 if v > 0 else -6)
        body.append(
            f'<text class="vlabel" x="{tx:.1f}" y="{y + 17}" text-anchor="{"start" if v > 0 else "end"}">{escape(fmt(v))}</text>'
        )
    return _svg(h, title, desc, "".join(body))
