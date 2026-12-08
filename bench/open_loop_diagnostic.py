#!/usr/bin/env python3
"""Optional fixed-rate open-loop tail-latency diagnostic using oha.

Measures p50/p90/p99/p99.9 latency without coordinated omission at target QPS
rates across a focused set of frameworks (typically `axum`, `rullst`, and
`rullst-minimal`) without adding overhead to the main 20-framework suite.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import containers  # noqa: E402
import loadgen_oha  # noqa: E402
from common import BENCH, BenchError, PHASE2_ENDPOINTS, endpoint_path, load_config, load_manifest  # noqa: E402
from system import cpu_split  # noqa: E402
from workload import static  # noqa: E402

OPEN_LOOP_DB_ENDPOINTS = ("db-single", "queries", "updates", "fortunes")


def _csv_items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_rates(raw: str) -> list[int]:
    rates = []
    for part in _csv_items(raw):
        value = int(part)
        if value <= 0:
            raise BenchError(f"target QPS rate must be positive, got {value}")
        rates.append(value)
    if not rates:
        raise BenchError("at least one QPS rate is required")
    return rates


def _fmt_num(value: float | None, digits: int = 2) -> str:
    return "–" if value is None else f"{value:,.{digits}f}"


def render_open_loop_markdown(records: list[dict]) -> str:
    """Render Markdown summary table for open-loop tail-latency measurements."""
    lines = [
        "## Open-Loop Tail Latency Diagnostic (`oha -q <QPS> --latency-correction`)",
        "",
        "| Framework | Endpoint | Target QPS | Achieved QPS | p50 (ms) | p90 (ms) | p99 (ms) | p99.9 (ms) | Max (ms) | Error rate |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for rec in records:
        lat = rec.get("latency_ms") or {}
        err = rec.get("error_rate")
        err_text = "0" if err == 0 else (f"{err * 100:.2f}%" if err is not None else "–")
        lines.append(
            f"| `{rec['framework']}` | `/{rec['endpoint']}` | {rec['target_qps']} | {_fmt_num(rec.get('achieved_rps'), 0)} | "
            f"{_fmt_num(lat.get('p50'))} | {_fmt_num(lat.get('p90'))} | {_fmt_num(lat.get('p99'))} | "
            f"{_fmt_num(lat.get('p99_9'))} | {_fmt_num(lat.get('max'))} | {err_text} |"
        )
    return "\n".join(lines) + "\n"


def _run_suite(args: argparse.Namespace) -> list[dict]:
    frameworks = _csv_items(args.frameworks)
    endpoints = _csv_items(args.endpoints)
    rates = _parse_rates(args.rates)
    for ep in endpoints:
        if ep in PHASE2_ENDPOINTS:
            raise BenchError(f"/{ep} is not supported in open-loop diagnostic (requires phase2 session/CSRF pairing)")
    config = load_config()
    oha_cfg = json.loads((BENCH / "loadgens.json").read_text())["oha"]
    split = cpu_split(config["server"]["cpus"], config["min_runner_cpus"], int(config["database"].get("cpus", 0)))
    os.sched_setaffinity(0, split["client"])
    needs_db = any(ep in OPEN_LOOP_DB_ENDPOINTS for ep in endpoints)
    records: list[dict] = []
    db_handle = None
    try:
        if needs_db:
            containers.start_database(config, split["database"])
            containers.set_statement_tracking(config, False)
            db_handle = containers.database_handle(config)
        for slug in frameworks:
            manifest = load_manifest(slug)
            if not args.no_build:
                containers.build_image(manifest)
            if needs_db:
                setup = containers.apply_db_setup(config, manifest)
                containers.reset_tables(config, setup["tables"] if setup else ())
            server = containers.start_server(manifest, config, split["server"], keep_logs=False)
            try:
                server.wait_ready(manifest.get("startup_timeout_s", 120))
                for ep in endpoints:
                    wl = static(endpoint_path(config, ep))
                    loadgen_oha.run_load(
                        args.oha, server.base_url, connections=args.connections, duration_s=args.warmup,
                        config=config, client_cpus=split["client"], server=server, database=db_handle,
                        db_cpus=split["database"], workload=wl, tool_config=oha_cfg,
                        workdir=args.out / "work" / slug / f"{ep}-warmup",
                    )
                    for rate in rates:
                        m = loadgen_oha.run_load(
                            args.oha, server.base_url, connections=args.connections, duration_s=args.duration,
                            config=config, client_cpus=split["client"], server=server, database=db_handle,
                            db_cpus=split["database"], workload=wl, tool_config=oha_cfg,
                            workdir=args.out / "work" / slug / f"{ep}-{rate}", rate_qps=rate,
                        )
                        records.append({
                            "framework": slug,
                            "endpoint": ep,
                            "target_qps": rate,
                            "achieved_rps": m.get("rps"),
                            "latency_ms": m.get("latency_ms"),
                            "error_rate": m.get("error_rate"),
                            "timeouts": m.get("timeouts"),
                            "aborted_at_deadline": m.get("aborted_at_deadline"),
                            "load_generator_bound": m.get("load_generator_bound"),
                        })
            finally:
                server.stop()
    finally:
        if needs_db:
            containers.remove(containers.DB_CONTAINER)
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Run fixed-rate open-loop oha tail-latency diagnostics.")
    parser.add_argument("--oha", type=Path, required=True)
    parser.add_argument("--frameworks", default="axum,rullst,rullst-minimal")
    parser.add_argument("--endpoints", default="json,db-single")
    parser.add_argument("--rates", default="1000,5000")
    parser.add_argument("--duration", type=int, default=15)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--connections", type=int, default=64)
    parser.add_argument("--out", type=Path, default=Path("open-loop-results"))
    parser.add_argument("--no-build", action="store_true")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    records = _run_suite(args)
    (args.out / "open-loop-summary.json").write_text(json.dumps({"records": records}, indent=2) + "\n", encoding="utf-8")
    md = render_open_loop_markdown(records)
    (args.out / "open-loop-summary.md").write_text(md, encoding="utf-8")
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write("\n" + md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
