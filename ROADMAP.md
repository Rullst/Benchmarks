# Benchmarks Roadmap

A planning document: intentions, not promises. It tracks planned additions to
this benchmark suite and cross-framework diagnostics, in the same spirit as
[Rullst's roadmap](https://github.com/Rullst/Rullst/blob/main/ROADMAP.md).

## Current state

- **Benchmarks v3** (phases 1 and 2, specified in
  [docs/v3-spec.md](docs/v3-spec.md)) spans 20 folders under
  [frameworks/](frameworks/) (16 ranked implementations including
  `laravel-rust` and `cot`, the Axum baseline, `axum-control`, `axum-no-ping`,
  and `rullst-minimal`).
- The latest published results on `main` were measured with stable **Rullst
  `13.0.0`** (published on crates.io on 2026-12-04), including `laravel-rust`,
  `cot`, SQL statements per request, container image size, and build time.

## Priority plan

### P0 — Stable 13.0 baseline & roadmap

1. **Published the Rullst `13.0.0` stable baseline** — **done**: recorded on the
   unchanged v3 harness as the official, immutable `13.0.0` reference for the
   `13.1` cycle.
2. **Keep this roadmap updated** alongside [README.md](README.md) and
   [CONTRIBUTING.md](CONTRIBUTING.md).

### P1 — Direct Rust full-stack peers & 13.1 cross-framework diagnostics

1. **Add Laravel for Rust** (`frameworks/laravel-rust`) — **done**: Tokio/Axum
   batteries-included framework (`laravel-rust` crate), measured alongside Rullst,
   Loco, and Topcoat.
2. **Add the three cross-framework diagnostics planned for Rullst 13.1**
   — **done** (reported in [benchmarks_results.md](benchmarks_results.md) and
   rendered on `/diagnostics/`, **not ranked**):
   - **Database statements per request** for each endpoint (reusing
     `pg_stat_statements`, which conformance already queries);
   - **Container image size** (recorded from `docker image inspect` after the
     build);
   - **Build time** (recorded with runner CPU and build-cache state disclosed,
     unranked because hosted runner CPU models vary).
3. **Add Cot** (`frameworks/cot`) — **done**: Django-inspired batteries-included
   Rust web framework, measured alongside Rullst, Loco, Topcoat, and Laravel
   for Rust.
4. **Rullst version-over-version comparison & open-loop tail-latency diagnostic**
   — **done**: `site/` renders `/history/` latest-vs-previous 12-endpoint deltas
   and `/diagnostics/` SQL/build tables (`bench/report.py` mirrors the comparison
   in `benchmarks_results.md`), plus an optional manual
   [`open-loop-diagnostic.yml`](.github/workflows/open-loop-diagnostic.yml)
   workflow using `oha -q <QPS> --latency-correction` for `axum` vs `rullst`.

### P2 — Rullst 13.1 performance cycle

- **Before-and-after Benchmarks v3 measurements** for the performance work in
  Rullst `13.1` (`save()` without a per-row transaction, generated middleware
  WAF fast path and stack cost, `html!` loops, and pools built outside `Orm`).
- **Scope boundary:** deep Rullst-only diagnostics (CPU flame graphs,
  allocation profiles, per-layer middleware measurements, SSE/WebSocket load,
  and workloads recorded from real applications) live in
  [Rullst/Rullst](https://github.com/Rullst/Rullst), not in this
  cross-framework repository.

### P3 — Optional post-13.1 expansions & v4 candidates

- **Add AdonisJS** (`frameworks/adonisjs`): full-stack TypeScript peer (Lucid
  ORM, built-in CSRF, sessions, validation, Edge templates), complementing
  Fastify and NestJS in the Node/TypeScript ecosystem.
- **Candidate ideas for a future v4** (addressing gaps documented under
  [What this benchmark does not measure](README.md#what-this-benchmark-does-not-measure)):
  - open-loop load testing for latency without coordinated omission;
  - HTTP/2, TLS, and response compression;
  - multipart forms, file uploads, and larger payloads;
  - login and password-hashing throughput as a dedicated measurement;
  - separating the database onto its own host or isolating network round-trip
    latency.

## Inclusion criteria for new frameworks

Each ranked implementation adds **3 GitHub Actions jobs × 5 rounds** per
official run and requires ongoing maintenance across all 12 endpoints and
monthly dependency updates. New additions should:

1. **Fill a real architectural or ecosystem gap** among full-stack or major
   reference frameworks rather than duplicating an already-represented stack.
2. **Follow the framework's own documented production recommendations**
   (release build, standard ORM/database layer, standard template engine,
   built-in or documented CSRF/session mechanisms, pinned base images and
   lockfile) as specified in [CONTRIBUTING.md](CONTRIBUTING.md).
3. **Pass every sequential and concurrent conformance check** with zero errors
   before entering official runs.
