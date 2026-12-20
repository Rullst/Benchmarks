"""Unit tests for Layer 2 version comparisons and open-loop oha diagnostics."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import loadgen_oha  # noqa: E402
import open_loop_diagnostic  # noqa: E402
import report  # noqa: E402
from workload import static  # noqa: E402


class VersionComparisonTests(unittest.TestCase):
    def test_requires_at_least_two_versions(self) -> None:
        self.assertEqual(report.version_comparison_table(None), "")
        self.assertEqual(report.version_comparison_table([{"version": "13.0.0"}]), "")

    def test_renders_ratios_and_percentage_deltas(self) -> None:
        versions = [
            {
                "version": "13.0.0-rc.2",
                "implementations": {
                    "rullst": {"status": "measured", "ratios": {"tier1.json.rps": 0.50, "tier3.idle_ram_mib": 1.20}},
                    "rullst-minimal": {"status": "measured", "ratios": {"tier1.json.rps": 1.00}},
                },
            },
            {
                "version": "13.0.0",
                "implementations": {
                    "rullst": {"status": "measured", "ratios": {"tier1.json.rps": 0.60, "tier3.idle_ram_mib": 1.20}},
                    "rullst-minimal": {"status": "measured", "ratios": {"tier1.json.rps": 1.05}},
                },
            },
        ]
        table = report.version_comparison_table(versions, current_version="13.0.0")
        self.assertIn("## Rullst version comparison (13.0.0-rc.2 → 13.0.0)", table)
        self.assertIn("| /json (req/s vs Axum) | 0.50 | 0.60 | +20.0% | 1.00 | 1.05 | +5.0% |", table)
        self.assertIn("| Idle RAM (vs Axum) | 1.20 | 1.20 | 0.0% | – | – | – |", table)
        # Each release ran on its own runners: the table says so, with this run's CPU-model effect when it has one.
        self.assertIn("same harness and resource limits but on different runners and CPU models", table)
        data = {"implementations": [{"slug": "loco", "name": "Loco", "language": "Rust"}],
                "rankings": {"categories": [{"kind": "throughput", "title": "Hello world", "entries": [
                    {"slug": "loco", "framework": "Loco", "status": "ranked",
                     "spread": {"scores": [0.35, 0.48],
                                "cpu_models": ["Intel(R) Xeon(R) PLATINUM 8573C", "AMD EPYC 9V45 96-Core Processor"]}},
                ]}]}}
        table = report.version_comparison_table(versions, current_version="13.0.0", data=data)
        self.assertIn("In this run alone, the CPU model moved Loco's Hello world score by 37% (0.35 on Xeon "
                      "PLATINUM 8573C, 0.48 on EPYC 9V45); a Δ of that size or smaller may come from the runners "
                      "rather than from Rullst.", table)


class OpenLoopOhaTests(unittest.TestCase):
    def test_parse_output_captures_p99_9_when_present(self) -> None:
        sample = json.dumps({
            "summary": {"total": 10.0, "average": 0.002, "slowest": 0.025},
            "latencyPercentiles": {"p50": 0.001, "p90": 0.004, "p99": 0.012, "p99.9": 0.021},
            "statusCodeDistribution": {"200": 10000},
            "errorDistribution": {},
        })
        parsed = loadgen_oha.parse_output(sample)
        self.assertEqual(parsed["latency_ms"]["p99_9"], 21.0)
        self.assertEqual(parsed["latency_ms"]["p99"], 12.0)

    def test_build_command_uses_rate_qps_and_latency_correction(self) -> None:
        cmd = loadgen_oha.build_command(
            Path("/usr/bin/oha"),
            "http://127.0.0.1:8080/",
            static("/json"),
            Path("/tmp"),
            connections=64,
            duration_s=15,
            threads=2,
            timeout_s=5,
            client_cpus=[2, 3],
            rate_qps=5000,
        )
        self.assertIn("-q", cmd)
        self.assertIn("5000", cmd)
        self.assertIn("--latency-correction", cmd)
        self.assertNotIn("-r", cmd)

    def test_build_command_rejects_non_positive_rate(self) -> None:
        with self.assertRaises(ValueError):
            loadgen_oha.build_command(
                Path("/usr/bin/oha"),
                "http://127.0.0.1:8080/",
                static("/json"),
                Path("/tmp"),
                connections=64,
                duration_s=15,
                threads=2,
                timeout_s=5,
                client_cpus=[2, 3],
                rate_qps=0,
            )

    def test_render_open_loop_markdown(self) -> None:
        md = open_loop_diagnostic.render_open_loop_markdown([
            {
                "framework": "rullst",
                "endpoint": "json",
                "target_qps": 5000,
                "achieved_rps": 4998.4,
                "latency_ms": {"p50": 0.42, "p90": 0.85, "p99": 1.64, "p99_9": 3.12, "max": 6.5},
                "error_rate": 0.0,
            }
        ])
        self.assertIn("| `rullst` | `/json` | 5000 | 4,998 | 0.42 | 0.85 | 1.64 | 3.12 | 6.50 | 0 |", md)


if __name__ == "__main__":
    unittest.main()
