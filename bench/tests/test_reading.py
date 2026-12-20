"""Unit tests of the conclusion before the Rullst reading (bench/reading.py rullst_conclusion)."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import aggregate  # noqa: E402
import reading  # noqa: E402
import site_summary  # noqa: E402
from test_bench import fake_job  # noqa: E402

TITLES = {"hello": "Hello world", "database": "Database", "application": "Application",
          "memory": "Memory (high-water mark)", "startup": "Startup"}
# Memory and Startup as most native implementations measure them: both values under the score's floor.
FLOORED = {"memory": {"value": 12.9, "reference": 17.1, "floor": 64, "peak_ram_mib": 12.9},
           "startup": {"value": 0.01, "reference": 0.01, "floor": 1.0, "startup_s": 0.01}}
LEVEL = {"hello": (1.0, True), "database": (1.03, True), "application": (0.98, True), "memory": (1.0, True),
         "startup": (1.0, True)}


def entry(slug: str, key: str, score: float | None, within: bool | None, status: str | None = None) -> dict:
    ranked = slug == "rullst"
    return {"slug": slug, "framework": slug, "status": status or ("ranked" if ranked else "diagnostic"),
            "score": score, "within_reference_margin": within if score is not None else None,
            "position": 1 if ranked and score is not None else None,
            "position_range": [1, 1] if ranked and score is not None else None, "tied_with": [],
            "detail": dict(FLOORED.get(key, {})) if score == 1.0 else {}}


def row(slug: str, name: str, variant: str, after: float | None, axum_after: float | None, written: bool) -> dict:
    metrics = {"tier1.world-update.rps": {"median": 1000.0},
               "tier1.world-update.rows_updated_per_request": {"median": 1.0 if written else 0.0}}
    if after is not None:
        metrics["application.ram_peak_mib"] = {"median": after}
    return {"slug": slug, "name": name, "variant": variant, "framework_version": "13.0.0", "status": "measured",
            "role": "diagnostic" if slug == "rullst-minimal" else "ranked", "metrics": metrics,
            "paired_baseline": {} if axum_after is None else {"application.ram_peak_mib": axum_after}}


def results(rullst: dict, minimal: dict | None = None, after: float | None = 472.0,
            axum_after: float | None = 928.0, stability: str | None = "pass", written: bool = True) -> dict:
    """Results with the given (score, within the tie margin) of each category for Rullst as generated and
    Rullst (minimal); a score of None is a category without a score (its status is "errors")."""
    categories = []
    for key, title in TITLES.items():
        entries = [entry("axum", key, 1.0, None, "reference")]
        for slug, scores in (("rullst", rullst), ("rullst-minimal", minimal)):
            if scores is not None and key in scores:
                score, within = scores[key]
                entries.append(entry(slug, key, score, within, None if score is not None else "errors"))
        categories.append({"key": key, "title": title, "entries": entries, "tie_rule": {"ranked": 14}})
    rows = [row("rullst", "Rullst", "as generated", after, axum_after, written),
            {"slug": "axum", "name": "Axum", "is_baseline": True, "status": "measured", "metrics": {}}]
    if minimal is not None:
        rows.append(row("rullst-minimal", "Rullst", "minimal", 471.0, 928.0, True))
    stability_entries = [] if stability is None else [{"slug": "rullst", "status": "ranked", "result": stability}]
    return {"rankings": {"categories": categories, "publish_overall": False,
                         "stability": {"entries": stability_entries}},
            "implementations": rows, "config": {"phase2": {"sessions": 125}}}


def point(points: list[str], start: str) -> str:
    found = [p for p in points if p.startswith(start)]
    if len(found) != 1:
        raise AssertionError(f"{len(found)} points start with {start!r}: {points}")
    return found[0]


class ConclusionTests(unittest.TestCase):
    def test_level_above_and_behind_with_the_minimal_row(self):
        data = results({"hello": (0.64, False), "database": (1.2, False), "application": (0.82, False),
                        "memory": (1.0, True), "startup": (1.0, True)},
                       minimal={"hello": (1.0, True), "database": (1.25, False), "application": (0.7, False),
                                "memory": (1.0, True), "startup": (1.0, True)})
        points = reading.rullst_conclusion(data)
        self.assertEqual(point(points, "Above Axum"), "Above Axum (outside the tie margin): Database 1.20×.")
        self.assertEqual(point(points, "Level with Axum"),
                         "Level with Axum (within the tie margin, ≈): Memory (high-water mark) 1.00× and Startup "
                         "1.00×; in Memory (high-water mark) and Startup, its value and Axum's both count as the "
                         "score's floor (64 MiB and 1 s).")
        self.assertEqual(point(points, "Behind Axum"),
                         "Behind Axum (outside the tie margin): Hello world 0.64× and Application 0.82×.")
        # Where it is behind, the minimal row says whether the gap is the production stack it leaves out.
        why = point(points, "Rullst (minimal)")
        self.assertIn("is level with Axum in Hello world 1.00×; the two applications are the same except for "
                      "`Server` and the middleware it adds (the WAF, CSRF protection, secure cookies and secure "
                      "headers, on in every generated application), so the gap there is what that stack, `Server` itself included, "
                      "cost on these 2-vCPU servers (how it splits between its parts was not measured)", why)
        self.assertNotIn("roughly", why)
        self.assertIn("; it is also behind Axum in Application 0.70×, so that stack does not account for all of "
                      "the gap there.", why)
        self.assertNotIn("Database", why)
        self.assertEqual(point(points, "Peak RAM"), "Peak RAM after the 125 logins of the application endpoints, "
                                                    "which no score includes: 472 MiB, against 928 MiB for Axum on "
                                                    "the same runners; among other things it reflects how many "
                                                    "memory-hard password hashes run at once during the logins, which "
                                                    "differs between implementations.")
        self.assertEqual(point(points, "Stability"),
                         "Stability (whether it keeps working under heavier load; not a score): pass.")
        self.assertEqual(len(points), 6)
        # The order: above, level, behind, the minimal row, RAM, stability.
        self.assertEqual([p.split(" ")[0] for p in points], ["Above", "Level", "Behind", "Rullst", "Peak",
                                                             "Stability"])
        for word in ("best", "fastest", "only", "blazing", "excellent", "impressive", "more secure"):
            self.assertNotIn(f" {word} ", " ".join(points).lower())

    def test_behind_everywhere_says_so_with_the_same_rule(self):
        behind = {key: (0.5, False) for key in TITLES}
        data = results(behind, minimal={key: (0.6, False) for key in TITLES}, stability="fail")
        points = reading.rullst_conclusion(data)
        self.assertEqual(points[0], "Behind Axum (outside the tie margin): Hello world 0.50×, Database 0.50×, "
                                    "Application 0.50×, Memory (high-water mark) 0.50× and Startup 0.50×.")
        self.assertFalse([p for p in points if p.startswith(("Level", "Above"))])
        self.assertTrue(points[1].startswith("Rullst (minimal), the same router, ORM and `html!` served by Axum's "
                                             "own server without `Server`, is also behind Axum in Hello world "
                                             "0.60×"))
        self.assertTrue(points[1].endswith("does not account for all of the gap there."))
        self.assertNotIn("gap there is what", points[1])
        self.assertIn("Stability (whether it keeps working under heavier load; not a score): fail.", points)
        pt = reading.rullst_conclusion(data, "pt_br")
        self.assertTrue(pt[0].startswith("Abaixo do Axum (fora da margem de empate): Hello world 0,50×, Banco de "
                                         "dados 0,50×"))
        self.assertIn("também fica abaixo do Axum em", pt[1])
        self.assertIn("Estabilidade (se continua funcionando sob carga mais pesada; não é uma pontuação): falhou.", pt)

    def test_the_same_rule_whichever_way_a_category_points(self):
        for score, start in ((1.2, "Above Axum (outside the tie margin): Database 1.20×."),
                             (0.8, "Behind Axum (outside the tie margin): Database 0.80×.")):
            data = results(dict(LEVEL, database=(score, False)))
            self.assertIn(start, reading.rullst_conclusion(data))
        level = reading.rullst_conclusion(results(LEVEL))
        self.assertTrue(level[0].startswith("Level with Axum (within the tie margin, ≈): Hello world 1.00×, "
                                            "Database 1.03×, Application 0.98×"))
        self.assertFalse([p for p in level if p.startswith(("Above", "Behind", "Rullst (minimal)"))])

    def test_a_minimal_row_above_axum_says_where_the_gap_comes_from(self):
        data = results(dict(LEVEL, hello=(0.8, False)), minimal={"hello": (1.2, False)})
        why = point(reading.rullst_conclusion(data), "Rullst (minimal)")
        self.assertIn("is level with or above Axum in Hello world 1.20×; the two applications are the same "
                      "except for `Server` and the middleware it adds", why)
        self.assertIn("so the gap there comes from that stack, `Server` itself included (how it splits between its "
                      "parts was not measured)", why)
        self.assertNotIn("roughly", why)
        pt = point(reading.rullst_conclusion(data, "pt_br"), "O Rullst (mínimo)")
        self.assertIn("fica empatado com o Axum ou acima dele em Hello world 1,20×; as duas aplicações diferem "
                      "apenas no `Server`", pt)
        self.assertIn("então a diferença ali vem dessa pilha, incluindo o próprio `Server`", pt)

    def test_without_the_minimal_row_the_gap_is_not_explained(self):
        data = results({"hello": (0.64, False), "database": (1.03, True)}, minimal=None)
        points = reading.rullst_conclusion(data)
        self.assertIn("Behind Axum (outside the tie margin): Hello world 0.64×.", points)
        self.assertFalse([p for p in points if "minimal" in p or "Server" in p])
        self.assertIn("No score: not measured in Application, Memory (high-water mark) and Startup.", points)
        # A minimal row without a score or a margin in that category says nothing there either.
        data = results({"hello": (0.64, False), "application": (0.8, False)},
                       minimal={"hello": (None, None), "application": (0.95, None)})
        self.assertFalse([p for p in reading.rullst_conclusion(data) if p.startswith("Rullst (minimal)")])

    def test_without_the_ram_after_the_logins(self):
        points = reading.rullst_conclusion(results(LEVEL, after=None))
        self.assertFalse([p for p in points if "RAM" in p])
        points = reading.rullst_conclusion(results(LEVEL, axum_after=None))
        self.assertEqual(point(points, "Peak RAM"), "Peak RAM after the 125 logins of the application endpoints, "
                                                    "which no score includes: 472 MiB; among other things it reflects "
                                                    "how many memory-hard password hashes run at once during the "
                                                    "logins, which differs between implementations.")
        pt = reading.rullst_conclusion(results(LEVEL, axum_after=None), "pt_br")
        self.assertEqual(point(pt, "Pico de RAM"), "Pico de RAM depois dos 125 logins dos endpoints de aplicação, "
                                                   "que nenhuma pontuação inclui: 472 MiB; entre outras coisas, ele "
                                                   "reflete quantos hashes de senha que consomem muita memória rodam "
                                                   "ao mesmo tempo durante os logins, o que varia entre as "
                                                   "implementações.")
        self.assertFalse([p for p in reading.rullst_conclusion(results(LEVEL, stability=None))
                          if p.startswith("Stability")])

    def test_scores_without_a_margin_and_categories_without_a_score(self):
        data = results({"hello": (0.9, None), "database": (None, None), "memory": (1.0, True)})
        points = reading.rullst_conclusion(data)
        self.assertIn("Without a tie margin to compare with Axum: Hello world 0.90×.", points)
        self.assertIn("No score: errors in Database; not measured in Application and Startup.", points)
        pt = reading.rullst_conclusion(data, "pt_br")
        self.assertIn("Sem pontuação: erros em Banco de dados; não medido em Aplicação e Inicialização.", pt)

    def test_a_put_that_did_not_write_marks_the_application_score(self):
        data = results(dict(LEVEL, application=(0.82, False)), minimal={"application": (0.94, True)}, written=False)
        points = reading.rullst_conclusion(data)
        self.assertIn("Behind Axum (outside the tie margin): Application 0.82× ‡.", points)
        self.assertTrue(points[-1].startswith("‡: an Application score that includes a PUT /world/{id} run"))
        self.assertTrue(reading.rullst_conclusion(data, "pt_br")[-1].startswith("‡: uma pontuação de Aplicação"))
        self.assertFalse([p for p in reading.rullst_conclusion(results(LEVEL)) if p.startswith("‡")])

    def test_both_languages_say_the_same_things(self):
        data = results({"hello": (0.64, False), "database": (1.2, False), "application": (0.82, False),
                        "memory": (1.0, True), "startup": (1.0, True)},
                       minimal={"hello": (1.0, True), "application": (0.7, False)}, after=1045.5, axum_after=928.0)
        english, portuguese = reading.rullst_conclusion(data), reading.rullst_conclusion(data, "pt_br")
        self.assertEqual(len(english), len(portuguese))
        scores, ram = re.compile(r"([0-9]+[.,][0-9]+)×"), re.compile(r"([0-9][0-9.,]*) MiB")
        for en, pt in zip(english, portuguese):
            self.assertEqual([s.replace(",", ".") for s in scores.findall(pt)], scores.findall(en))
            self.assertEqual([r.replace(".", "") for r in ram.findall(pt)],
                             [r.replace(",", "") for r in ram.findall(en)])
        self.assertIn("1.046 MiB", " ".join(portuguese))
        self.assertIn("0,64×", " ".join(portuguese))

    def test_no_scores_and_the_published_files(self):
        self.assertEqual(reading.rullst_conclusion(results({})), [])
        self.assertEqual(reading.reading_markdown(results({})), reading.NO_SCORES["en"])
        jobs = [fake_job(slug, scale) for slug, scale in (("rullst", 0.5), ("rullst-minimal", 1.0), ("actix", 1.1))]
        jobs[1]["implementations"]["rullst-minimal"]["manifest"].update(name="Rullst", variant="minimal",
                                                                         role="diagnostic")
        combined = aggregate.combine(jobs, ["rullst", "rullst-minimal", "actix"])
        doc = site_summary.site_summary(combined)
        self.assertEqual(set(doc["conclusion"]), {"en", "pt_br"})
        self.assertTrue(doc["conclusion"]["en"])
        self.assertEqual(len(doc["conclusion"]["en"]), len(doc["conclusion"]["pt_br"]))
        markdown = reading.reading_markdown(combined)
        self.assertTrue(markdown.startswith(reading.CONCLUSION["en"]["lead"] + "\n\n- "))
        self.assertTrue(markdown.endswith("([Authorship](#authorship))."))
        self.assertIn("\n\nRullst as `cargo rullst new` generates it", markdown)
        empty = site_summary.site_summary(aggregate.combine([fake_job("loco", 1.0)], ["loco"]))
        self.assertEqual(empty["conclusion"], {"en": [], "pt_br": []})

    def test_the_connection_pool_caveat_and_the_runners_of_the_minimal_row(self):
        data = results(dict(LEVEL, hello=(0.62, False)), minimal={"hello": (1.03, True)})
        for key, score in (("database", 1.24), ("application", 1.16)):
            category = next(c for c in data["rankings"]["categories"] if c["key"] == key)
            category["entries"].append(entry("axum-no-ping", key, score, False))
        rows = {r["slug"]: r for r in data["implementations"]}
        rows["rullst"]["runners"] = ["AMD EPYC 7763 64-Core Processor", "Intel(R) Xeon(R) 6975P-C"]
        rows["rullst-minimal"]["runners"] = ["Intel(R) Xeon(R) 6975P-C", "AMD EPYC 7763 64-Core Processor"]
        # A release before the ORM's change kept SQLx's test.
        rows["rullst"]["framework_version"] = "13.0.0-alpha.6"
        points = reading.rullst_conclusion(data)
        pool = point(points, "Database and Application partly measure")
        self.assertIn("(SQLx's default), as Rullst's ORM in this release also does; Axum with that test switched "
                      "off, an unranked diagnostic, scored 1.24× in Database and 1.16× in Application.", pool)
        self.assertIn("1.03× (measured on runners with the same CPU models: EPYC 7763, Xeon 6975P-C);",
                      point(points, "Rullst (minimal)"))
        rows["rullst"]["framework_version"] = "13.1.0-rc.1"
        rows["rullst-minimal"]["runners"] = ["AMD EPYC 9V74 80-Core Processor"]
        points = reading.rullst_conclusion(data)
        self.assertIn("which Rullst's ORM skips unless a connection has been idle for at least 500 ms;",
                      point(points, "Database and Application partly measure"))
        self.assertIn("1.03× (measured on runners whose CPU models differ from those of Rullst as generated);",
                      point(points, "Rullst (minimal)"))
        pt = reading.rullst_conclusion(data, "pt_br")
        self.assertIn("pontuou 1,24× em Banco de dados e 1,16× em Aplicação.",
                      point(pt, "Banco de dados e Aplicação medem em parte"))
        # Without the diagnostic there is no caveat to give numbers for.
        self.assertFalse([p for p in reading.rullst_conclusion(results(LEVEL)) if "connection-pool" in p])

    def test_the_site_fixture_has_the_conclusion_this_code_writes(self):
        import json
        fixture = Path(__file__).resolve().parents[2] / "site" / "tests" / "fixtures" / "results"
        latest = json.loads((fixture / "latest.json").read_text())
        site = json.loads((fixture / "site.json").read_text())
        data = dict(latest, implementations=latest["results"] + latest["not_measured"])
        self.assertEqual(site["conclusion"], {lang: reading.rullst_conclusion(data, lang) for lang in reading.LANGS})


if __name__ == "__main__":
    unittest.main()
