//! `/history/`: the Rullst variants across measured Rullst versions (versions.json), with the load
//! generator of each run, since numbers from different load generators are not comparable.

use rullst::html;
use rullst::html::Markup;

use crate::charts::{self, Scale, Tone};
use crate::context::Ctx;
use crate::data::{RowStatus, VersionEntry};
use crate::dates::Date;
use crate::format::{self, DASH};
use crate::layout::{Page, Section, page_head, readme, rich, table_region};

const VARIANTS: [(&str, &str); 2] = [("rullst", "as generated"), ("rullst-minimal", "minimal")];
const THROUGHPUT: [(&str, &str); 3] =
    [("tier1.json.rps", "/json req/s"), ("tier1.db-single.rps", "/db-single req/s"), ("tier1.html.rps", "/html req/s")];
const COSTS: [(&str, &str); 2] = [("tier2.latency_ms.p99", "Tier 2 p99"), ("tier3.load_ram_peak_mib", "Peak RAM")];

const DELTA_METRICS: [(&str, &str); 16] = [
    ("tier1.text.rps", "/text (req/s vs Axum)"),
    ("tier1.json.rps", "/json (req/s vs Axum)"),
    ("tier1.html.rps", "/html (req/s vs Axum)"),
    ("tier1.db-single.rps", "/db-single (req/s vs Axum)"),
    ("tier1.queries.rps", "/queries (req/s vs Axum)"),
    ("tier1.updates.rps", "/updates (req/s vs Axum)"),
    ("tier1.fortunes.rps", "/fortunes (req/s vs Axum)"),
    ("tier1.world.rps", "GET /world/{id} (req/s vs Axum)"),
    ("tier1.worlds.rps", "/worlds (req/s vs Axum)"),
    ("tier1.world-update.rps", "PUT /world/{id} (req/s vs Axum)"),
    ("tier1.form.rps", "POST /form (req/s vs Axum)"),
    ("tier1.me.rps", "/me (req/s vs Axum)"),
    ("hot_rows.latency_ms.p99", "Hot rows p99 (vs Axum)"),
    ("tier2.latency_ms.p99", "Tier 2 p99 (vs Axum)"),
    ("tier3.idle_ram_mib", "Idle RAM (vs Axum)"),
    ("tier3.load_ram_peak_mib", "Peak RAM (vs Axum)"),
];

/// What limits a comparison of two published runs, shown when both versions are in versions.json.
/// It is the generator's text: the stored results are never edited.
fn comparisons() -> [(&'static str, &'static str, Markup); 1] {
    [(
        "13.0.0-alpha.6",
        "13.0.0-rc.1",
        html! {
            "Rullst 13.0.0-rc.1 pings a pooled PostgreSQL connection before handing it out only when it has been "
            "idle for at least 500 ms; 13.0.0-alpha.6 pinged on every acquisition, SQLx's default. That change likely "
            "accounts for most of the Database change (0.79× to 1.03×): on EPYC 9V74, the one runner CPU both runs "
            "used, the ratio to Axum of requests per CPU-second of the server and PostgreSQL went from 0.84 to 1.01 "
            "for /db-single, 0.88 to 1.08 for /queries and 0.72 to 0.89 for /fortunes, while /text stayed at 0.55 "
            "and 0.56. No run measured 13.0.0-rc.1 with the ping on, and the runners changed (13.0.0-alpha.6: two "
            "EPYC 7763 jobs and one EPYC 9V74; 13.0.0-rc.1: two EPYC 9V45 and one EPYC 9V74, where Rullst's ratios "
            "on EPYC 9V45 were 0.08 to 0.13 higher than on EPYC 9V74), so part of the Database change, and the "
            "Hello world change (0.50× to 0.64×), comes from the runners. Application is not comparable between "
            "the two runs: the 13.0.0-alpha.6 run used the harness before "
            <a href="https://github.com/Rullst/Benchmarks/commit/c24153c">"c24153c"</a>
            ", whose PUT /world/{id} mostly sent the value already stored, so Rullst's "<code>"RowSnapshot"</code>
            " save mostly wrote nothing (PUT /world/{id}: 1.16× Axum in 13.0.0-alpha.6, 0.56× in 13.0.0-rc.1)."
        },
    )]
}

pub fn page(ctx: &Ctx) -> Page {
    let root = "../";
    let versions = &ctx.results.versions.versions;
    let generators = &ctx.results.load_generators;
    let mut values = Vec::new();
    for entry in versions {
        for (slug, _) in VARIANTS {
            if let Some(imp) = entry.implementations.get(slug) {
                values.extend(THROUGHPUT.iter().filter_map(|(k, _)| imp.ratios.get(*k).copied().flatten()));
            }
        }
    }
    let scale = Scale::new(values);
    let headers: Markup = THROUGHPUT
        .iter()
        .map(|(_, title)| html! { <th scope="col" class="score-head">{*title}{charts::axis(&scale)}</th> })
        .chain(COSTS.iter().map(|(_, title)| html! { <th scope="col" class="num">{*title}</th> }))
        .collect();
    let rows: Markup = versions
        .iter()
        .zip(generators)
        .rev()
        .map(|(entry, generator)| version_rows(root, entry, generator, &scale))
        .collect();
    let notes: Markup = versions
        .iter()
        .rev()
        .filter(|v| !v.note.is_empty())
        .map(|v| html! { <li><b>{v.version.as_str()}": "</b>{rich(&v.note)}</li> })
        .collect();
    let any_notes = versions.iter().any(|v| !v.note.is_empty());
    let measured = |version: &str| versions.iter().any(|v| v.version == version);
    let comparisons: Vec<Markup> = comparisons()
        .into_iter()
        .filter(|(from, to, _)| measured(from) && measured(to))
        .map(|(from, to, text)| html! { <li><b>{from}" and "{to}": "</b>{text}</li> })
        .collect();
    let any_comparison = !comparisons.is_empty();
    let comparisons: Markup = comparisons.into_iter().collect();
    let table = html! {
        <table class="ranking history">
            <caption>"Ratios to Axum measured on the same runners (1.00 = Axum). Requests/s: higher is better. "
                "Tier 2 p99 latency and peak RAM: above 1.00 means more latency or more RAM than Axum."</caption>
            <thead><tr>
                <th scope="col">"Rullst version"</th>
                <th scope="col">"Measured"</th>
                <th scope="col">"Load generator"</th>
                <th scope="col">"Variant"</th>
                {headers}
            </tr></thead>
            {rows}
        </table>
    };
    let lede = html! {
        <p>"Every Rullst release on crates.io is measured once, with the newest harness; each version keeps its "
           "own results file. Rows from runs with different load generators or scoring rules are not comparable "
           "in absolute numbers or positions; the ratios to Axum are always measured with the same tool in the same "
           "job. "<a href={readme("history")}>"History of the method"</a></p>
    };
    let body = html! {
        {page_head("Across versions", "Rullst across measured versions", lede)}
        <section class="section" aria-labelledby="versions">
            <h2 id="versions">"Ratios to Axum per version"</h2>
            {table_region("Rullst across versions", table)}
        </section>
        {version_delta(versions, generators)}
        @if any_comparison {
            <section class="section" aria-labelledby="comparing">
                <h2 id="comparing">"Comparing two runs"</h2>
                <ul class="footnotes">{comparisons}</ul>
            </section>
        }
        @if any_notes {
            <section class="section" aria-labelledby="version-notes">
                <h2 id="version-notes">"Version notes"</h2>
                <ul class="footnotes">{notes}</ul>
            </section>
        }
        <section class="section" aria-labelledby="before">
            <h2 id="before">"Before the rebuild"</h2>
            <p>"The results measured by hand on a laptop on 22 June 2026 are kept for the record in "
               <a href="https://github.com/Rullst/Benchmarks/blob/main/history/2026-06-22-laptop.md">"history/2026-06-22-laptop.md"</a>
               "; they used different hardware and code and are not comparable."</p>
        </section>
    };
    Page {
        path: "history/".to_string(),
        title: "History".to_string(),
        description: "Rullst's ratios to Axum across measured Rullst versions.".to_string(),
        section: Section::History,
        results: true,
        body,
    }
}

fn version_rows(root: &str, entry: &VersionEntry, generator: &str, scale: &Scale) -> Markup {
    let measured = Date::parse(&entry.measured_from).map(|d| d.to_string()).unwrap_or(DASH.to_string());
    let file = format!("{root}data/{}", entry.file);
    let span = VARIANTS.len();
    let lines: Markup = VARIANTS
        .iter()
        .enumerate()
        .map(|(i, (slug, variant))| {
            let imp = entry.implementations.get(*slug);
            let measured_ok = imp.is_some_and(|i| matches!(i.status, RowStatus::Measured | RowStatus::Crashed));
            let tone = if *slug == "rullst" { Tone::Ranked } else { Tone::Unranked };
            let bars: Markup = THROUGHPUT
                .iter()
                .map(|(key, title)| {
                    let value = imp.filter(|_| measured_ok).and_then(|i| i.ratios.get(*key).copied().flatten());
                    let text = value.map(|v| format!("{v:.2}")).unwrap_or(DASH.to_string());
                    let name = format!("Rullst {} ({variant}), {title}", entry.version);
                    html! { <td class="score-cell"><span class="score-value">{text}</span>{charts::bar(value, scale, tone, &name)}</td> }
                })
                .collect();
            let costs: Markup = COSTS
                .iter()
                .map(|(key, _)| {
                    let value = imp.filter(|_| measured_ok).and_then(|i| i.ratios.get(*key).copied().flatten());
                    html! { <td class="num">{format::num(value, 2)}</td> }
                })
                .collect();
            let status = match imp {
                None => Some("not in this run".to_string()),
                Some(_) if !measured_ok => Some("not measured".to_string()),
                _ => None,
            };
            html! {
                <tr>
                    @if i == 0 {
                        <th scope="rowgroup" rowspan={span}><a href={file.as_str()}>{entry.version.as_str()}</a></th>
                        <td rowspan={span} class="nowrap">{measured.as_str()}</td>
                        <td rowspan={span}>{generator}</td>
                    }
                    <td class="nowrap">{*variant}@if let Some(status) = status { " "<span class="muted">"("{status}")"</span> }</td>
                    {bars}
                    {costs}
                </tr>
            }
        })
        .collect();
    html! { <tbody class="group">{lines}</tbody> }
}

fn version_ratio(entry: &VersionEntry, slug: &str, key: &str) -> Option<f64> {
    let imp = entry.implementations.get(slug)?;
    if !matches!(imp.status, RowStatus::Measured | RowStatus::Crashed) {
        return None;
    }
    imp.ratios.get(key).copied().flatten()
}

fn format_delta(prev: Option<f64>, curr: Option<f64>) -> String {
    match (prev, curr) {
        (Some(p), Some(c)) if p > 0.0 => {
            let pct = (c - p) / p * 100.0;
            if pct.abs() < 0.05 { "0.0%".to_string() } else { format!("{pct:+.1}%") }
        }
        _ => DASH.to_string(),
    }
}

fn version_delta(versions: &[VersionEntry], generators: &[String]) -> Option<Markup> {
    if versions.len() < 2 {
        return None;
    }
    let prev = &versions[versions.len() - 2];
    let curr = &versions[versions.len() - 1];
    let rows: Vec<Markup> = DELTA_METRICS
        .iter()
        .filter_map(|(key, label)| {
            let r_prev = version_ratio(prev, "rullst", key);
            let r_curr = version_ratio(curr, "rullst", key);
            let m_prev = version_ratio(prev, "rullst-minimal", key);
            let m_curr = version_ratio(curr, "rullst-minimal", key);
            if r_prev.is_none() && r_curr.is_none() && m_prev.is_none() && m_curr.is_none() {
                return None;
            }
            Some(html! {
                <tr>
                    <th scope="row">{*label}</th>
                    <td class="num">{format::times_or_dash(r_prev)}</td>
                    <td class="num">{format::times_or_dash(r_curr)}</td>
                    <td class="num">{format_delta(r_prev, r_curr)}</td>
                    <td class="num">{format::times_or_dash(m_prev)}</td>
                    <td class="num">{format::times_or_dash(m_curr)}</td>
                    <td class="num">{format_delta(m_prev, m_curr)}</td>
                </tr>
            })
        })
        .collect();
    if rows.is_empty() {
        return None;
    }
    let rows: Markup = rows.into_iter().collect();
    let prev_gen = generators.get(versions.len() - 2).map(String::as_str).unwrap_or("unknown");
    let curr_gen = generators.get(versions.len() - 1).map(String::as_str).unwrap_or("unknown");
    let gen_note = if prev_gen == curr_gen {
        format!("Both runs used {curr_gen}.")
    } else {
        format!(
            "These runs used different load generators ({prev_gen} vs {curr_gen}); ratios to Axum are measured \
             inside each run, while absolute numbers are not comparable."
        )
    };
    let heading = format!("Latest vs previous ({} → {})", prev.version, curr.version);
    let table = html! {
        <table class="plain">
            <caption>"Ratios to Axum inside each release's run (1.00 = Axum). Throughput: higher is better "
                "(positive Δ means faster relative to Axum). Latency and RAM: lower is better "
                "(negative Δ means lower latency or RAM relative to Axum). Each release was measured in its own "
                "run, with the same harness and resource limits but on different runners and CPU models, so a Δ "
                "also contains the difference between those runners: the CPU model alone moves a score by several "
                "percent within one run (see each category's job scores). "{gen_note}</caption>
            <thead><tr>
                <th scope="col">"Metric"</th>
                <th scope="col" class="num">{format!("Rullst {}", prev.version)}</th>
                <th scope="col" class="num">{format!("Rullst {}", curr.version)}</th>
                <th scope="col" class="num">"Rullst Δ"</th>
                <th scope="col" class="num">{format!("Minimal {}", prev.version)}</th>
                <th scope="col" class="num">{format!("Minimal {}", curr.version)}</th>
                <th scope="col" class="num">"Minimal Δ"</th>
            </tr></thead>
            <tbody>{rows}</tbody>
        </table>
    };
    Some(html! {
        <section class="section" aria-labelledby="latest-vs-previous">
            <h2 id="latest-vs-previous">{heading}</h2>
            {table_region("Latest vs previous Rullst release", table)}
        </section>
    })
}
