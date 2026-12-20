"""bench/chart.py: the README chart of Rullst's scores relative to Axum."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chart  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / "site" / "tests" / "fixtures" / "results" / "latest.json"


def entry(slug: str, score: float | None, jobs: list[tuple[float, str]] = (), margin: float | None = None,
          level: bool = False) -> dict:
    return {"slug": slug, "score": score, "within_reference_margin": level,
            "reference_margin": {"percent": margin} if margin is not None else None,
            "spread": {"scores": [s for s, _ in jobs], "cpu_models": [m for _, m in jobs]}}


def document(no_ping: float | None = 1.24) -> dict:
    jobs = [(0.62, "Intel(R) Xeon(R) 6973P-C"), (0.58, "AMD EPYC 7763 64-Core Processor")]
    categories = []
    for key, title in (("hello", "Hello world"), ("database", "Database"), ("application", "Application"),
                       ("memory", "Memory (high-water mark)")):
        entries = [entry("axum", 1.0), entry("rullst", 0.6, jobs, margin=6.28),
                   entry("rullst-minimal", 1.03, [(1.04, "Intel(R) Xeon(R) 6973P-C")], level=True)]
        if no_ping is not None:
            entries.append(entry("axum-no-ping", 1.0 if key == "hello" else no_ping))
        categories.append({"key": key, "title": title, "entries": entries})
    return {"rullst_version": "13.1.0-rc.1", "measured_from": "2026-12-19T09:44:42Z",
            "measured_to": "2026-12-20T11:48:11Z", "baseline": "axum",
            "run": {"id": "50472175216", "url": "https://github.com/Rullst/Benchmarks/actions/runs/50472175216"},
            "results": [{"slug": "axum", "framework_version": "0.8.9"}], "rankings": {"categories": categories}}


class ChartTests(unittest.TestCase):
    def test_draws_the_throughput_categories_from_the_results(self):
        data = chart.chart_data(document())
        self.assertEqual([p["key"] for p in data["panels"]], ["hello", "database", "application"])
        self.assertEqual(data["reference"], "0.8.9")
        self.assertEqual(data["models"], ["Intel(R) Xeon(R) 6973P-C", "AMD EPYC 7763 64-Core Processor"])
        hello = data["panels"][0]
        self.assertEqual([r["slug"] for r in hello["rows"]], ["rullst", "rullst-minimal"])
        self.assertEqual(hello["rows"][0]["jobs"], [(0.62, "Intel(R) Xeon(R) 6973P-C"),
                                                    (0.58, "AMD EPYC 7763 64-Core Processor")])
        for mode in chart.THEMES:
            svg = chart.render_svg(data, mode)
            root = ET.fromstring(svg)  # well-formed
            self.assertEqual(root.get("role"), "img")
            self.assertIn("0.60×", svg)
            self.assertIn("1.03×", svg)
            self.assertIn("EPYC 7763", svg)
            # The no-ping line where it is apart from Axum, not in Hello world where it is level with it.
            self.assertEqual(svg.count("stroke-dasharray"), 2)
            # Its label ends left of the line, with a halo in the surface colour over the lines behind it.
            surface = chart.THEMES[mode]["surface"]
            self.assertEqual(svg.count(f'text-anchor="end" fill="{chart.THEMES[mode]["muted"]}" '
                                       f'stroke="{surface}" stroke-width="6" stroke-linejoin="round" '
                                       'paint-order="stroke"'), 2)
            self.assertIn("Axum without the pool&apos;s connection test: 1.24×", svg.replace("'", "&apos;"))
            # Ratios only: no requests/s and nothing about other releases.
            self.assertNotRegex(svg, r"req/s|requests/s|13\.0\.")
            self.assertEqual(svg, chart.render_svg(chart.chart_data(document()), mode))
        light, dark = (chart.render_svg(data, mode) for mode in ("light", "dark"))
        self.assertIn('fill="#ffffff"', light)
        self.assertIn('fill="#0d1117"', dark)

    def test_the_text_alternative_and_the_readme_block(self):
        data = chart.chart_data(document())
        text = chart.description(data)
        self.assertIn("Hello world: Rullst as generated 0.60× (jobs: 0.62× on Xeon 6973P-C, 0.58× on EPYC 7763)", text)
        self.assertIn("Axum without the connection test 1.24×", text)
        block = chart.chart_markdown(document())
        self.assertTrue(block.startswith("<picture>"))
        self.assertIn('<source media="(prefers-color-scheme: dark)" srcset="results/charts/rullst-vs-axum-dark.svg">',
                      block)
        self.assertIn('<img src="results/charts/rullst-vs-axum-light.svg" width="760" alt="', block)
        self.assertIn("| Hello world | Rullst as generated | 0.60× (±6.3%) | 0.62× (Xeon 6973P-C), 0.58× (EPYC 7763) |",
                      block)
        self.assertIn("| Database | Axum without the connection test | 1.24× | – |", block)
        self.assertIn("[Run 50472175216](https://github.com/Rullst/Benchmarks/actions/runs/50472175216)", block)
        for word in ("faster", "fastest", "best", "beats", "outperforms"):
            self.assertNotIn(word, block.lower())
        self.assertIn('srcset="https://example.org/c/rullst-vs-axum-dark.svg"',
                      chart.chart_markdown(document(), "https://example.org/c"))

    def test_without_rullst_scores_or_the_no_ping_row(self):
        empty = {"rankings": {"categories": []}}
        self.assertIsNone(chart.chart_data(empty))
        self.assertEqual(chart.chart_markdown(empty), "No Rullst scores in these results, so there is no chart.")
        svg = chart.render_svg(chart.chart_data(document(no_ping=None)), "light")
        self.assertNotIn("stroke-dasharray", svg)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = chart.write_charts(document(), root)
            self.assertEqual([p.name for p in paths], ["rullst-vs-axum-light.svg", "rullst-vs-axum-dark.svg"])
            self.assertEqual(chart.write_charts(empty, root), [])
            self.assertFalse(any(p.exists() for p in paths))

    def test_the_published_results_fit_the_image(self):
        data = chart.chart_data(json.loads(FIXTURE.read_text()))
        svg = chart.render_svg(data, "light")
        width = float(ET.fromstring(svg).get("width"))
        for x in re.findall(r'<text x="([0-9.]+)"', svg):
            self.assertLess(float(x), width)
        low, high = chart._bounds(data)
        self.assertLessEqual(low, min(s for p in data["panels"] for r in p["rows"] for s, _ in r["jobs"]))
        self.assertGreaterEqual(high, max(s for p in data["panels"] for r in p["rows"] for s, _ in r["jobs"]))
        self.assertIn(1.0, chart._ticks(low, high))


if __name__ == "__main__":
    unittest.main()
