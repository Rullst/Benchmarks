"""The README chart: Rullst's throughput scores relative to Axum, from results/latest.json.

One panel per throughput category (Hello world, Database, Application), a row
for Rullst as generated and one for Rullst (minimal), the diagnostic without
`Server`. Each job (runner) is a mark whose shape names its CPU model, the bar
is the category score (all jobs pooled), the solid line is Axum (1.00) and the
dashed line is Axum with SQLx's test of each pooled connection switched off
(the axum-no-ping diagnostic) where it differs from Axum. The axis is
logarithmic, so 0.5× and 2× sit at the same distance from 1.00. No absolute
requests/s and no comparison between releases: each release ran on other
runners.

Standard library only, and deterministic: the same latest.json gives the same
bytes. `python3 bench/chart.py [results/latest.json]` rewrites the files.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from report import short_cpu

START = "<!-- chart:start -->"
END = "<!-- chart:end -->"
# Served from the repository, next to the results they are drawn from.
DIRECTORY = "results/charts"
STEM = "rullst-vs-axum"
CATEGORIES = ("hello", "database", "application")
ROWS = (("rullst", "Rullst as generated", "production middleware on"),
        ("rullst-minimal", "Rullst (minimal)", "diagnostic: no Server"))
NO_PING = "axum-no-ping"
# Draw the no-ping line only where it is visibly apart from Axum's.
NO_PING_MIN_GAP = 0.02
SHAPES = ("circle", "square", "triangle", "diamond", "triangle-down")

# dataviz reference palette: categorical slots 1 and 2, validated for colour-vision deficiencies against each
# surface (scripts/validate_palette.js); the surfaces are GitHub's light and dark page backgrounds.
THEMES = {
    "light": {"surface": "#ffffff", "ink": "#191919", "muted": "#5c5c5c", "grid": "#e7e7e7", "axis": "#8f8f8f",
              "series": ("#257de0", "#f47230")},
    "dark": {"surface": "#0d1117", "ink": "#efefef", "muted": "#a8a8a8", "grid": "#262b33", "axis": "#7a7f87",
             "series": ("#338ced", "#e76624")},
}

WIDTH = 760
LABEL_X = 16
PLOT_X0 = 236
PLOT_X1 = 668
VALUE_X = 682
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
TICKS = (0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2.0, 2.5,
         3.0, 4.0, 5.0)
LANE = 8          # vertical distance between the jobs of one row
ROW = 48          # height of one row
HEADER = 26       # a panel's title line
PANEL_GAP = 14


def _entry(category: dict, slug: str) -> dict | None:
    return next((e for e in category.get("entries", []) if e.get("slug") == slug), None)


def chart_data(document: dict) -> dict | None:
    """What the chart draws, from a latest.json document; None without a Rullst score to draw."""
    categories = {c["key"]: c for c in (document.get("rankings") or {}).get("categories", [])}
    panels, models = [], []
    for key in CATEGORIES:
        category = categories.get(key)
        if not category:
            continue
        rows = []
        for (slug, label, note), colour in zip(ROWS, range(len(ROWS))):
            entry = _entry(category, slug)
            if not entry or entry.get("score") is None:
                continue
            spread = entry.get("spread") or {}
            jobs = [(score, model) for score, model in zip(spread.get("scores") or [], spread.get("cpu_models") or [])
                    if score]
            for _, model in jobs:
                if model not in models:
                    models.append(model)
            rows.append({"slug": slug, "label": label, "note": note, "colour": colour, "score": entry["score"],
                         "jobs": jobs, "margin": (entry.get("reference_margin") or {}).get("percent"),
                         "level": bool(entry.get("within_reference_margin"))})
        if not any(r["slug"] == "rullst" for r in rows):
            continue
        no_ping = _entry(category, NO_PING)
        no_ping = no_ping.get("score") if no_ping else None
        panels.append({"key": key, "title": category.get("title", key), "rows": rows, "no_ping": no_ping})
    if not panels:
        return None
    run = document.get("run") or {}
    return {"version": document.get("rullst_version", ""), "run": run.get("id", ""), "run_url": run.get("url", ""),
            "from": (document.get("measured_from") or "")[:10], "to": (document.get("measured_to") or "")[:10],
            "reference": _reference_version(document),
            "panels": panels, "models": models[:len(SHAPES)]}


def _reference_version(document: dict) -> str:
    axum = next((r for r in document.get("results", []) if r.get("slug") == document.get("baseline", "axum")), {})
    return axum.get("framework_version") or axum.get("version") or ""


def _bounds(chart: dict) -> tuple[float, float]:
    values = [1.0]
    for panel in chart["panels"]:
        if panel["no_ping"]:
            values.append(panel["no_ping"])
        for row in panel["rows"]:
            values += [row["score"]] + [score for score, _ in row["jobs"]]
    low, high = min(values) / 1.06, max(values) * 1.06
    low = max([t for t in TICKS if t <= low] or [TICKS[0]])
    high = min([t for t in TICKS if t >= high] or [TICKS[-1]])
    return low, high


def _ticks(low: float, high: float) -> list[float]:
    ticks = [t for t in TICKS if low <= t <= high]
    # Keep at least ~28 px between labels: drop ticks too close to the one before (never 1.0).
    kept: list[float] = []
    span = math.log(high / low)
    for tick in ticks:
        if kept and tick != 1.0 and math.log(tick / kept[-1]) / span * (PLOT_X1 - PLOT_X0) < 28:
            continue
        kept.append(tick)
    return kept


def _x(value: float, low: float, high: float) -> float:
    return PLOT_X0 + math.log(value / low) / math.log(high / low) * (PLOT_X1 - PLOT_X0)


def _f(value: float) -> str:
    """A coordinate with one decimal, without a trailing .0."""
    text = f"{value:.1f}"
    return text[:-2] if text.endswith(".0") else text


def _times(value: float) -> str:
    return f"{value:.2f}×"


def _tick_label(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".") if value != 1.0 else "1.00"


def _text_width(text: str, size: float) -> float:
    """An estimate of the rendered width, enough to keep labels inside the image."""
    return len(text) * size * 0.5


def _shape(shape: str, x: float, y: float, fill: str, ring: str) -> str:
    common = f'fill="{fill}" stroke="{ring}" stroke-width="2"'
    if shape == "circle":
        return f'<circle cx="{_f(x)}" cy="{_f(y)}" r="5" {common}/>'
    if shape == "square":
        return f'<rect x="{_f(x - 4.5)}" y="{_f(y - 4.5)}" width="9" height="9" {common}/>'
    if shape == "diamond":
        points = [(x, y - 6), (x + 6, y), (x, y + 6), (x - 6, y)]
    elif shape == "triangle":
        points = [(x, y - 6), (x + 5.5, y + 4.5), (x - 5.5, y + 4.5)]
    else:
        points = [(x, y + 6), (x + 5.5, y - 4.5), (x - 5.5, y - 4.5)]
    return f'<polygon points="{" ".join(f"{_f(px)},{_f(py)}" for px, py in points)}" {common}/>'


def _date_range(chart: dict) -> str:
    start, end = chart["from"], chart["to"]
    return start if not end or end == start else f"{start} to {end}"


def title(chart: dict) -> str:
    return f"Rullst {chart['version']}: throughput scores relative to Axum (1.00 = Axum, higher is better)"


def description(chart: dict) -> str:
    """The text alternative: every value the chart draws."""
    lines = [f"{title(chart)}. Ratio to Axum {chart['reference']} measured on the same runner in alternating "
             f"rounds, log scale. Run {chart['run']}, {_date_range(chart)}."]
    for panel in chart["panels"]:
        parts = []
        for row in panel["rows"]:
            jobs = ", ".join(f"{_times(s)} on {short_cpu(m)}" for s, m in row["jobs"])
            parts.append(f"{row['label']} {_times(row['score'])}" + (f" (jobs: {jobs})" if jobs else ""))
        if panel["no_ping"] is not None:
            parts.append(f"Axum without the connection test {_times(panel['no_ping'])}")
        lines.append(f"{panel['title']}: " + "; ".join(parts) + ".")
    return " ".join(lines)


def render_svg(chart: dict, mode: str) -> str:
    theme = THEMES[mode]
    low, high = _bounds(chart)
    shapes = {model: SHAPES[i] for i, model in enumerate(chart["models"])}
    out: list[str] = []
    y = 28
    out.append(f'<text x="{LABEL_X}" y="{y}" font-size="16" font-weight="600" fill="{theme["ink"]}">'
               f'{escape(title(chart))}</text>')
    y += 20
    subtitle = (f"Ratio to Axum {chart['reference']} on the same runner, alternating rounds; log scale. "
                f"Run {chart['run']}, {_date_range(chart)}.")
    out.append(f'<text x="{LABEL_X}" y="{y}" font-size="12" fill="{theme["muted"]}">{escape(subtitle)}</text>')
    # Key: the job marks by CPU model, then the bar.
    y += 24
    x = LABEL_X
    out.append(f'<text x="{x}" y="{y + 4}" font-size="12" fill="{theme["ink"]}">One mark per job (runner), by CPU '
               f'model:</text>')
    x += _text_width("One mark per job (runner), by CPU model:", 12) + 10
    for model in chart["models"]:
        out.append(_shape(shapes[model], x + 6, y, theme["muted"], theme["surface"]))
        label = short_cpu(model)
        out.append(f'<text x="{_f(x + 16)}" y="{y + 4}" font-size="12" fill="{theme["ink"]}">{escape(label)}</text>')
        x += 16 + _text_width(label, 12) + 14
    y += 20
    out.append(f'<rect x="{LABEL_X + 3}" y="{y - 7}" width="3" height="14" fill="{theme["muted"]}"/>')
    out.append(f'<text x="{LABEL_X + 14}" y="{y + 4}" font-size="12" fill="{theme["ink"]}">Bar and number: the '
               f'category score, all jobs pooled.</text>')
    y += 16
    plot_top = y
    # Panels.
    body: list[str] = []
    lines: list[str] = []
    for panel in chart["panels"]:
        top = y
        body.append(f'<text x="{LABEL_X}" y="{_f(y + 17)}" font-size="13" font-weight="600" '
                    f'fill="{theme["ink"]}">{escape(panel["title"])}</text>')
        y += HEADER
        rows_top = y
        for row in panel["rows"]:
            centre = y + ROW / 2
            colour = theme["series"][row["colour"]]
            body.append(f'<text x="{LABEL_X + 12}" y="{_f(centre - 2)}" font-size="13" '
                        f'fill="{theme["ink"]}">{escape(row["label"])}</text>')
            body.append(f'<text x="{LABEL_X + 12}" y="{_f(centre + 13)}" font-size="11" '
                        f'fill="{theme["muted"]}">{escape(row["note"])}</text>')
            body.append(f'<rect x="{LABEL_X}" y="{_f(centre - 12)}" width="4" height="24" rx="2" fill="{colour}"/>')
            # The score under the job marks and taller than them, so both stay visible where they meet.
            score_x = _x(row["score"], low, high)
            body.append(f'<rect x="{_f(score_x - 1.5)}" y="{_f(centre - 20)}" width="3" height="40" rx="1.5" '
                        f'fill="{colour}"/>')
            count = len(row["jobs"])
            for i, (score, model) in enumerate(row["jobs"]):
                lane = centre + (i - (count - 1) / 2) * LANE
                body.append(_shape(shapes.get(model, "circle"), _x(score, low, high), lane, colour,
                                   theme["surface"]))
            body.append(f'<text x="{VALUE_X}" y="{_f(centre + 5)}" font-size="13" font-weight="600" '
                        f'fill="{theme["ink"]}">{_times(row["score"])}</text>')
            y += ROW
        bottom = y
        if panel["no_ping"] is not None and abs(panel["no_ping"] - 1.0) >= NO_PING_MIN_GAP:
            nx = _x(panel["no_ping"], low, high)
            lines.append(f'<line x1="{_f(nx)}" y1="{_f(rows_top - 4)}" x2="{_f(nx)}" y2="{_f(bottom)}" '
                         f'stroke="{theme["ink"]}" stroke-width="1.5" stroke-dasharray="5 4"/>')
            label = f"Axum without the pool's connection test: {_times(panel['no_ping'])}"
            width = _text_width(label, 11)
            # Right-aligned to end just left of its line; to its right only when it would reach the labels.
            anchor, lx = ("end", nx - 6) if nx - 6 - width >= PLOT_X0 else ("start", nx + 6)
            # A halo in the surface colour hides the grid and Axum lines behind the glyphs.
            body.append(f'<text x="{_f(lx)}" y="{_f(top + 17)}" font-size="11" text-anchor="{anchor}" '
                        f'fill="{theme["muted"]}" stroke="{theme["surface"]}" stroke-width="6" '
                        f'stroke-linejoin="round" paint-order="stroke">{escape(label)}</text>')
        y += PANEL_GAP
    plot_bottom = y - PANEL_GAP + 4
    # Grid, then Axum's line, under the marks.
    grid = []
    ticks = _ticks(low, high)
    for tick in ticks:
        tx = _x(tick, low, high)
        if tick == 1.0:
            continue
        grid.append(f'<line x1="{_f(tx)}" y1="{plot_top}" x2="{_f(tx)}" y2="{_f(plot_bottom)}" '
                    f'stroke="{theme["grid"]}" stroke-width="1"/>')
    ax = _x(1.0, low, high)
    grid.append(f'<line x1="{_f(ax)}" y1="{plot_top}" x2="{_f(ax)}" y2="{_f(plot_bottom)}" '
                f'stroke="{theme["ink"]}" stroke-width="1.5"/>')
    grid.append(f'<line x1="{PLOT_X0}" y1="{_f(plot_bottom)}" x2="{PLOT_X1}" y2="{_f(plot_bottom)}" '
                f'stroke="{theme["axis"]}" stroke-width="1"/>')
    axis = []
    for tick in ticks:
        tx = _x(tick, low, high)
        weight = ' font-weight="600"' if tick == 1.0 else ""
        axis.append(f'<text x="{_f(tx)}" y="{_f(plot_bottom + 16)}" font-size="11" text-anchor="middle"{weight} '
                    f'fill="{theme["ink"] if tick == 1.0 else theme["muted"]}">{_tick_label(tick)}</text>')
    axis.append(f'<text x="{_f(ax)}" y="{_f(plot_bottom + 31)}" font-size="11" text-anchor="middle" '
                f'font-weight="600" fill="{theme["ink"]}">Axum</text>')
    axis.append(f'<text x="{PLOT_X0}" y="{_f(plot_bottom + 31)}" font-size="11" fill="{theme["muted"]}">'
                f'← lower than Axum</text>')
    axis.append(f'<text x="{PLOT_X1}" y="{_f(plot_bottom + 31)}" font-size="11" text-anchor="end" '
                f'fill="{theme["muted"]}">higher than Axum →</text>')
    height = math.ceil(plot_bottom + 44)
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
            f'viewBox="0 0 {WIDTH} {height}" role="img" aria-labelledby="title desc" font-family="{FONT}">\n'
            f'<title id="title">{escape(title(chart))}</title>\n'
            f'<desc id="desc">{escape(description(chart))}</desc>\n'
            f'<rect width="{WIDTH}" height="{height}" fill="{theme["surface"]}"/>\n')
    return head + "\n".join(grid + lines + out + body + axis) + "\n</svg>\n"


def chart_markdown(document: dict, prefix: str = DIRECTORY) -> str:
    """The README block: the picture (light and dark), what it shows and the data as a table."""
    chart = chart_data(document)
    if chart is None:
        return "No Rullst scores in these results, so there is no chart."
    light, dark = f"{prefix}/{STEM}-light.svg", f"{prefix}/{STEM}-dark.svg"
    alt = (f"Dot chart of Rullst {chart['version']}'s Hello world, Database and Application scores relative to "
           "Axum, for Rullst as generated and Rullst (minimal); the values are in the table below.")
    lines = [
        "<picture>",
        f'  <source media="(prefers-color-scheme: dark)" srcset="{dark}">',
        f'  <img src="{light}" width="760" alt="{escape(alt, {chr(34): "&quot;"})}">',
        "</picture>", "",
        f"Score relative to Axum {chart['reference']} measured on the same runner in alternating rounds (1.00 = "
        "Axum; higher means more requests/s, or fewer server and PostgreSQL CPU-seconds per request when either "
        "side was client-bound). Marks: one job (runner) each; bar: the category score, all jobs pooled. Rullst "
        "(minimal) is the same application without `Server` and its middleware, an unranked diagnostic; the dashed "
        "line is Axum with SQLx's test of each pooled connection switched off, also unranked. "
        f"[Run {chart['run']}]({chart['run_url']}), {_date_range(chart)}; the tie margins, the method and what "
        "these numbers do not cover are below.", "",
        "<details><summary>Chart data</summary>", "",
        "| Category | Row | Score | Jobs (CPU model) |",
        "| --- | --- | ---: | --- |",
    ]
    for panel in chart["panels"]:
        for row in panel["rows"]:
            jobs = ", ".join(f"{_times(s)} ({short_cpu(m)})" for s, m in row["jobs"]) or "–"
            margin = f" (±{row['margin']:.1f}%{' ≈' if row['level'] else ''})" if row["margin"] is not None else ""
            lines.append(f"| {panel['title']} | {row['label']} | {_times(row['score'])}{margin} | {jobs} |")
        if panel["no_ping"] is not None:
            lines.append(f"| {panel['title']} | Axum without the connection test | {_times(panel['no_ping'])} | – |")
    lines += ["", "± is the row's tie margin against Axum; ≈ marks a score within it.", "", "</details>"]
    return "\n".join(lines)


def write_charts(document: dict, root: Path) -> list[Path]:
    """Write the light and dark SVGs under root/results/charts (removing them when there is nothing to draw)."""
    chart = chart_data(document)
    paths = [root / DIRECTORY / f"{STEM}-{mode}.svg" for mode in THEMES]
    if chart is None:
        for path in paths:
            path.unlink(missing_ok=True)
        return []
    for path, mode in zip(paths, THEMES):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_svg(chart, mode))
    return paths


def main(argv: list[str]) -> int:
    from common import ROOT
    from report import replace_between_markers
    source = Path(argv[0]) if argv else ROOT / "results" / "latest.json"
    document = json.loads(source.read_text())
    for path in write_charts(document, ROOT):
        print(path.relative_to(ROOT))
    readme = ROOT / "README.md"
    readme.write_text(replace_between_markers(readme.read_text(), chart_markdown(document), START, END))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
