"""A plain-language reading of the results for Rullst as generated, written from the data.

The README's "What this means for Rullst" block shows it (`reading_rullst`
in latest.json); results/site.json carries it in English and Brazilian
Portuguese for the Rullst website and the results website (site/). It states positions, scores
and RAM with the same wording whichever way they point, and says who
maintains the benchmark. Both languages say the same things.

The conclusion (`rullst_conclusion`, `conclusion` in site.json, the list at
the top of the README block) comes before it: each category against Axum by
the tie margin the tables mark with "≈", what Rullst (minimal) shows where
Rullst as generated is behind (with whether the two ran on the same CPU
models), the connection-pool caveat of the Database and Application scores
with the no-ping diagnostic's scores, the RAM after the logins and the
stability check, under the same rules whichever way the numbers point. The
minimal row's sentence says what the gap is without claiming how it splits
between the stack's parts, which no run measures.
"""

from __future__ import annotations

from release_check import semver_key
from report import PUT_SIGN, _label, _stat, _times, put_flags, short_cpu

SUBJECT = "rullst"
DISCLOSURE = ("This benchmark is maintained by Rullst's maintainer, who also wrote every implementation in it and "
              "designed the method.")
LANGS = ("en", "pt_br")
# The wording of each language; numbers in pt_br use a decimal comma and a dot for thousands.
WORDS = {
    "en": {
        "position": "position {first}{of}", "positions": "positions {first}–{last}{of}", "of": " of {ranked}",
        "in_position": "{place}",
        "group": "in the same group as {names}",
        "closest": "the closest {verb} {names}", "closest_one": "score{where} is", "closest_many": "scores{where} are",
        "outside": " outside its group", "and": " and ", "higher": "higher", "lower": "lower",
        "subject": "Rullst as `cargo rullst new` generates it ({version}, with its production middleware)",
        "overall": "{subject} is in {place} in the overall score, at {score}× Axum (Axum = 1.00)",
        "no_overall": "{subject} has no overall position in these results.",
        "by_category": "By category: ", "status": "{title}: {status}", "unplaced": "{title}: {score}×, without a position",
        "placed": "{title} {place} ({score}×)",
        "memory": "Memory: its RAM high-water mark under the Tier 3 load was {peak} (Axum: {axum} on the same runners)",
        "floor": ", both counted as the {floor} MiB floor of the Memory score",
        "after": "; after the {logins} logins of the application endpoints its peak was {after}",
        "after_axum": " (Axum: {axum})", "after_end": ", which no score includes",
        "put": "Its Application figure, and through it the overall score, is affected by this run's "
               "PUT /world/{{id}} problem ({sign}): most of its measured PUT requests did not write, so its PUT "
               "ratio and its Application score are higher than they would be with a write.",
        "disclosure": DISCLOSURE, "in": "in",
        "titles": {}, "statuses": {},
    },
    "pt_br": {
        "position": "posição {first}{of}", "positions": "posições {first}–{last}{of}", "of": " de {ranked}",
        "in_position": "na {place}",
        "group": "no mesmo grupo que {names}",
        "closest": "{verb} {names}", "closest_one": "a pontuação mais próxima{where} é",
        "closest_many": "as pontuações mais próximas{where} são",
        "outside": " fora do grupo", "and": " e ", "higher": "acima", "lower": "abaixo",
        "subject": "O Rullst como o `cargo rullst new` o gera ({version}, com o middleware de produção dele)",
        "overall": "{subject} está {place} na pontuação geral, com {score}× o Axum (Axum = 1,00)",
        "no_overall": "{subject} não tem posição geral nestes resultados.",
        "by_category": "Por categoria: ", "status": "{title}: {status}", "unplaced": "{title}: {score}×, sem posição",
        "placed": "{title}: {place} ({score}×)",
        "memory": "Memória: o pico de RAM dele sob a carga do Tier 3 foi de {peak} (Axum: {axum} nas mesmas máquinas)",
        "floor": ", ambos contados como o piso de {floor} MiB da pontuação de Memória",
        "after": "; depois dos {logins} logins dos endpoints de aplicação, o pico dele foi de {after}",
        "after_axum": " (Axum: {axum})", "after_end": ", que nenhuma pontuação inclui",
        "put": "O número de Aplicação dele, e por meio dele a pontuação geral, é afetado pelo problema do "
               "PUT /world/{{id}} desta rodada ({sign}): a maioria das requisições PUT medidas dele não gravou, então a "
               "razão do PUT e a pontuação de Aplicação dele são mais altas do que seriam com uma gravação.",
        "disclosure": "Este benchmark é mantido pelo mantenedor do Rullst, que também escreveu todas as "
                      "implementações dele e projetou o método.",
        "in": "em",
        "titles": {"hello": "Hello world", "database": "Banco de dados", "application": "Aplicação",
                   "memory": "Memória (pico)", "startup": "Inicialização"},
        "statuses": {"errors": "erros", "incomplete": "incompleto", "not comparable": "não comparável",
                     "not measured": "não medido", "unstable": "instável"},
    },
}
# The plural form of "the in-place phrase": "na posição 4" but "nas posições 4–5".
IN_PLURAL = {"pt_br": "nas {place}"}
NO_SCORES = {"en": "Rullst as generated has no scores in these results.",
             "pt_br": "O Rullst como gerado não tem pontuações nestes resultados."}

# The diagnostic row: Rullst's router, ORM and html! without `Server` (frameworks/rullst-minimal).
MINIMAL = "rullst-minimal"
# The diagnostic row: the Axum baseline with SQLx's test of each pooled connection before use switched off.
NO_PING = "axum-no-ping"
# The first Rullst release whose ORM tests a pooled connection before use only after 500 ms idle.
POOL_TEST_CHANGED = "13.0.0-rc.1"
# The units of a score floor that both values can be under (Memory, Startup).
FLOOR_UNITS = {"memory": " MiB", "startup": " s"}
# The wording of the conclusion. Each category goes in the list of its comparison with Axum: within the tie
# margin (the tables' "≈"), outside it above or below 1.00×, without a margin, or without a score.
CONCLUSION = {
    "en": {
        "lead": "In short, for Rullst as generated (Axum = 1.00×):",
        "above": "Above Axum (outside the tie margin): {items}.",
        "level": "Level with Axum (within the tie margin, ≈): {items}{floor}.",
        "floor": "; in {titles}, its value and Axum's both count as the score's floor ({floors})",
        "behind": "Behind Axum (outside the tie margin): {items}.",
        "unmargined": "Without a tie margin to compare with Axum: {items}.",
        "no_score": "No score: {items}.", "status_in": "{status} in {titles}",
        "minimal": "Rullst (minimal), the same router, ORM and `html!` served by Axum's own server without `Server`,",
        "stack": "`Server`'s production stack (the WAF, CSRF protection, secure cookies and secure headers, on in "
                 "every generated application)",
        "layers": "the WAF, CSRF protection, secure cookies and secure headers, on in every generated application",
        "minimal_level": "{minimal} is level with Axum in {items}{runners}; the two applications are the same "
                         "except for `Server` and the middleware it adds ({layers}), so the gap there is what "
                         "that stack, `Server` itself included, cost on these 2-vCPU servers (how it splits "
                         "between its parts was not measured)",
        "minimal_above": "{minimal} is level with or above Axum in {items}{runners}; the two applications are "
                         "the same except for `Server` and the middleware it adds ({layers}), so the gap there "
                         "comes from that stack, `Server` itself included (how it splits between its parts was "
                         "not measured)",
        "same_runners": " (measured on runners with the same CPU models: {models})",
        "other_runners": " (measured on runners whose CPU models differ from those of Rullst as generated)",
        "pool": "Database and Application partly measure connection-pool defaults: Axum, the reference, tests each "
                "pooled connection with a round trip before use (SQLx's default){rullst}; Axum with that test "
                "switched off, an unranked diagnostic, scored {scores}.",
        "pool_rullst": ", which Rullst's ORM skips unless a connection has been idle for at least 500 ms",
        "pool_rullst_old": ", as Rullst's ORM in this release also does",
        "minimal_behind": "{minimal} is also behind Axum in {items}, so {stack} does not account for all of the gap "
                          "there",
        "minimal_behind_again": "it is also behind Axum in {items}, so that stack does not account for all of the "
                                "gap there",
        "logins": "Peak RAM after the {logins} logins of the application endpoints, which no score includes: {after}"
                  "{axum}; among other things it reflects how many memory-hard password hashes run at once during "
                  "the logins, which differs between implementations.",
        "logins_axum": ", against {axum} for Axum on the same runners",
        "stability": "Stability (whether it keeps working under heavier load; not a score): {result}.",
        "results": {},
        "put": "{sign}: an Application score that includes a PUT /world/{{id}} run that did not write in most "
               "measured requests, so it is higher than it would be with a write.",
        "and": " and ",
    },
    "pt_br": {
        "lead": "Em resumo, para o Rullst como gerado (Axum = 1,00×):",
        "above": "Acima do Axum (fora da margem de empate): {items}.",
        "level": "Empatado com o Axum (dentro da margem de empate, ≈): {items}{floor}.",
        "floor": "; em {titles}, o valor dele e o do Axum contam como o piso da pontuação ({floors})",
        "behind": "Abaixo do Axum (fora da margem de empate): {items}.",
        "unmargined": "Sem margem de empate para comparar com o Axum: {items}.",
        "no_score": "Sem pontuação: {items}.", "status_in": "{status} em {titles}",
        "minimal": "O Rullst (mínimo), com o mesmo roteador, o mesmo ORM e o mesmo `html!` servidos pelo próprio "
                   "servidor do Axum, sem o `Server`,",
        "stack": "pilha de produção do `Server` (o WAF, a proteção contra CSRF, os cookies seguros e os cabeçalhos "
                 "seguros, ligados em toda aplicação gerada)",
        "layers": "o WAF, a proteção contra CSRF, os cookies seguros e os cabeçalhos seguros, ligados em toda "
                  "aplicação gerada",
        "minimal_level": "{minimal} fica empatado com o Axum em {items}{runners}; as duas aplicações diferem apenas "
                         "no `Server` e no middleware que ele adiciona ({layers}), então a diferença ali é o que essa "
                         "pilha, incluindo o próprio `Server`, custou nestes servidores de 2 vCPUs (como ela se "
                         "divide entre as partes não foi medido)",
        "minimal_above": "{minimal} fica empatado com o Axum ou acima dele em {items}{runners}; as duas aplicações "
                         "diferem apenas no `Server` e no middleware que ele adiciona ({layers}), então a diferença "
                         "ali vem dessa pilha, incluindo o próprio `Server` (como ela se divide entre as partes não "
                         "foi medido)",
        "same_runners": " (medido em máquinas com os mesmos modelos de CPU: {models})",
        "other_runners": " (medido em máquinas com modelos de CPU diferentes dos do Rullst como gerado)",
        "pool": "Banco de dados e Aplicação medem em parte os padrões do pool de conexões: o Axum, a referência, "
                "testa cada conexão do pool com uma ida e volta antes de usá-la (o padrão do SQLx){rullst}; o Axum "
                "com esse teste desligado, um diagnóstico sem posição, pontuou {scores}.",
        "pool_rullst": ", o que o ORM do Rullst faz só com uma conexão ociosa há pelo menos 500 ms",
        "pool_rullst_old": ", como o ORM do Rullst nesta versão também faz",
        "minimal_behind": "{minimal} também fica abaixo do Axum em {items}, então a {stack} não explica toda a "
                          "diferença ali",
        "minimal_behind_again": "ele também fica abaixo do Axum em {items}, então essa pilha não explica toda a "
                                "diferença ali",
        "logins": "Pico de RAM depois dos {logins} logins dos endpoints de aplicação, que nenhuma pontuação inclui: "
                  "{after}{axum}; entre outras coisas, ele reflete quantos hashes de senha que consomem muita memória "
                  "rodam ao mesmo tempo durante os logins, o que varia entre as implementações.",
        "logins_axum": ", contra {axum} do Axum nas mesmas máquinas",
        "stability": "Estabilidade (se continua funcionando sob carga mais pesada; não é uma pontuação): {result}.",
        "results": {"pass": "passou", "warn": "alerta", "fail": "falhou"},
        "put": "{sign}: uma pontuação de Aplicação que inclui um PUT /world/{{id}} que não gravou na maioria das "
               "requisições medidas, então ela é mais alta do que seria com uma gravação.",
        "and": " e ",
    },
}


def _decimal(text: str, lang: str) -> str:
    """English digits as the language writes them: 1,045.5 -> 1.045,5 in pt_br."""
    return text.translate(str.maketrans(",.", ".,")) if lang == "pt_br" else text


def _x(value: float, lang: str) -> str:
    return _decimal(_times(value), lang)


def _place(entry: dict, ranked: int | None, lang: str = "en") -> str:
    words = WORDS[lang]
    first, last = entry.get("position_range") or [entry["position"], entry["position"]]
    of = words["of"].format(ranked=ranked) if ranked else ""
    if first == last:
        return words["position"].format(first=first, of=of)
    return words["positions"].format(first=first, last=last, of=of)


def _in_place(entry: dict, ranked: int | None, lang: str) -> str:
    first, last = entry.get("position_range") or [entry["position"], entry["position"]]
    template = IN_PLURAL.get(lang, WORDS[lang]["in_position"]) if first != last else WORDS[lang]["in_position"]
    return template.format(place=_place(entry, ranked, lang))


def _neighbours(entries: list[dict], entry: dict, names: dict, lang: str = "en") -> str:
    """The implementations in the subject's group and the nearest ranked scores outside it."""
    words = WORDS[lang]
    ranked = [e for e in entries if e["status"] == "ranked" and e.get("score") is not None]
    group = [e for e in ranked if e["slug"] in entry.get("tied_with", [])]
    above = [e for e in ranked if e["score"] > entry["score"] and e not in group]
    below = [e for e in ranked if e["score"] < entry["score"] and e not in group]
    parts = []
    if group:
        parts.append(words["group"].format(names=", ".join(f"{names.get(e['slug'], e['framework'])} "
                                                           f"({_x(e['score'], lang)}×)" for e in group)))
    outside = []
    if above:
        nearest = min(above, key=lambda e: e["score"])
        outside.append(f"{names.get(nearest['slug'], nearest['framework'])} ({_x(nearest['score'], lang)}×, "
                       f"{words['higher']})")
    if below:
        nearest = max(below, key=lambda e: e["score"])
        outside.append(f"{names.get(nearest['slug'], nearest['framework'])} ({_x(nearest['score'], lang)}×, "
                       f"{words['lower']})")
    if outside:
        where = words["outside"] if group else ""
        verb = (words["closest_many"] if len(outside) > 1 else words["closest_one"]).format(where=where)
        parts.append(words["closest"].format(verb=verb, names=words["and"].join(outside)))
    return "; ".join(parts)


def _ram(value, lang: str = "en") -> str:
    return _decimal(f"{value:,.0f}", lang) + " MiB"


def _cells(categories: dict, slug: str) -> dict:
    """The entry of `slug` in each category (None where it has none), in the categories' order."""
    return {key: next((e for e in c["entries"] if e["slug"] == slug), None) for key, c in categories.items()}


def _subject(data: dict) -> tuple[dict, dict, dict] | None:
    """(rows by slug, categories by key, Rullst as generated's entries), or None when it has no scores."""
    rows = {r["slug"]: r for r in data.get("implementations", [])}
    categories = {c["key"]: c for c in (data.get("rankings") or {}).get("categories", [])}
    cells = _cells(categories, SUBJECT)
    if SUBJECT not in rows or not any(e and e.get("score") is not None for e in cells.values()):
        return None
    return rows, categories, cells


def rullst_reading(data: dict, lang: str = "en") -> list[str]:
    """The sentences of the reading, or [] when Rullst as generated has no scores in these results."""
    words = WORDS[lang]
    rankings = data.get("rankings") or {}
    found = _subject(data)
    if not found:
        return []
    rows, categories, cells = found
    row = rows[SUBJECT]
    names = {slug: _label(r) for slug, r in rows.items()}
    version = row.get("framework_version") or data.get("rullst_version") or ""
    sentences = []
    overall = next((e for e in (rankings.get("overall") or {}).get("entries", []) if e["slug"] == SUBJECT), None)
    subject = words["subject"].format(version=version)
    if rankings.get("publish_overall") and overall and overall.get("position"):
        ranked = sum(1 for e in rankings["overall"]["entries"] if e["status"] == "ranked" and e.get("score"))
        around = _neighbours(rankings["overall"]["entries"], overall, names, lang)
        sentences.append(words["overall"].format(subject=subject, place=_in_place(overall, ranked, lang),
                                                 score=_x(overall["score"], lang))
                         + (f"; {around}" if around else "") + ".")
    else:
        sentences.append(words["no_overall"].format(subject=subject))
    parts = []
    for key, entry in cells.items():
        title = words["titles"].get(key, categories[key]["title"])
        if not entry or entry.get("score") is None:
            status = entry["status"] if entry else "not measured"
            parts.append(words["status"].format(title=title, status=words["statuses"].get(status, status)))
        elif entry.get("position") is None:
            parts.append(words["unplaced"].format(title=title, score=_x(entry["score"], lang)))
        else:
            place = _place(entry, categories[key].get("tie_rule", {}).get("ranked"), lang)
            parts.append(words["placed"].format(title=title, place=place, score=_x(entry["score"], lang)))
    sentences.append(words["by_category"] + "; ".join(parts) + ".")
    memory = cells.get("memory") or {}
    detail = memory.get("detail") or {}
    peak, axum = detail.get("peak_ram_mib"), detail.get("reference")
    if peak is not None and axum is not None:
        floor = detail.get("floor")
        text = words["memory"].format(peak=_ram(peak, lang), axum=_ram(axum, lang))
        if floor and peak <= floor and axum <= floor:
            text += words["floor"].format(floor=f"{floor:.0f}")
        after = (_stat(row, "application.ram_peak_mib") or {}).get("median")
        axum_after = (row.get("paired_baseline") or {}).get("application.ram_peak_mib")
        logins = (data.get("config", {}).get("phase2") or {}).get("sessions", 125)
        if after is not None:
            text += (words["after"].format(logins=logins, after=_ram(after, lang))
                     + (words["after_axum"].format(axum=_ram(axum_after, lang)) if axum_after is not None else "")
                     + words["after_end"])
        sentences.append(text + ".")
    if SUBJECT in put_flags(data.get("implementations", []))["flagged"]:
        sentences.append(words["put"].format(sign=PUT_SIGN))
    sentences.append(words["disclosure"])
    return sentences


def _comparison(entry: dict | None) -> str:
    """How a category entry compares with Axum's 1.00×: "level" within the tie margin (the tables' "≈"), "above" or
    "behind" outside it, "unmargined" (a score without a margin) or "no_score"."""
    if not entry or entry.get("score") is None:
        return "no_score"
    within = entry.get("within_reference_margin")
    if within is None:
        return "unmargined"
    if within:
        return "level"
    return "above" if entry["score"] > 1 else "behind"


def _join(items: list[str], lang: str) -> str:
    """"a, b and c" ("a, b e c")."""
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + CONCLUSION[lang]["and"] + items[-1]


def _floor(key: str, entry: dict, lang: str) -> str | None:
    """The score's floor with its unit when both values are under it (so both count as the floor)."""
    detail = entry.get("detail") or {}
    floor, value, reference = detail.get("floor"), detail.get("value"), detail.get("reference")
    if key not in FLOOR_UNITS or not floor or value is None or reference is None:
        return None
    return _decimal(f"{floor:g}", lang) + FLOOR_UNITS[key] if value <= floor and reference <= floor else None


def _runners_clause(rows: dict, lang: str) -> str:
    """Whether Rullst as generated and Rullst (minimal) ran on runners with the same CPU models ("" when a row
    does not say)."""
    own, minimal = (rows.get(SUBJECT) or {}).get("runners"), (rows.get(MINIMAL) or {}).get("runners")
    if not own or not minimal:
        return ""
    if sorted(own) == sorted(minimal):
        return CONCLUSION[lang]["same_runners"].format(models=", ".join(short_cpu(m) for m in own))
    return CONCLUSION[lang]["other_runners"]


def _pool_point(data: dict, rows: dict, categories: dict, lang: str) -> str | None:
    """The connection-pool caveat of the Database and Application scores, with the no-ping diagnostic's scores
    (None without them)."""
    words = CONCLUSION[lang]
    scores = []
    for key in ("database", "application"):
        cell = next((e for e in (categories.get(key) or {}).get("entries", []) if e["slug"] == NO_PING), None)
        if cell and cell.get("score") is not None:
            scores.append(f"{_x(cell['score'], lang)}× {WORDS[lang]['in']} "
                          f"{WORDS[lang]['titles'].get(key, categories[key]['title'])}")
    if not scores:
        return None
    version = (rows.get(SUBJECT) or {}).get("framework_version") or data.get("rullst_version") or ""
    rullst = words["pool_rullst"] if semver_key(version) >= semver_key(POOL_TEST_CHANGED) else words["pool_rullst_old"]
    return words["pool"].format(rullst=rullst, scores=_join(scores, lang))


def rullst_conclusion(data: dict, lang: str = "en") -> list[str]:
    """The points of the conclusion shown before the reading, or [] when Rullst as generated has no scores.

    Every category goes in one list by the same rule (_comparison); for the
    categories where Rullst as generated is behind Axum, Rullst (minimal)'s
    comparison there says whether the gap is the production stack it leaves
    out. A missing minimal row, RAM figure or stability result leaves its
    point out.
    """
    words = CONCLUSION[lang]
    found = _subject(data)
    if not found:
        return []
    rows, categories, cells = found
    flagged = put_flags(data.get("implementations", []))["flagged"]
    signed = []

    def title(key: str) -> str:
        return WORDS[lang]["titles"].get(key, categories[key]["title"])

    def scored(key: str, entry: dict) -> str:
        sign = key == "application" and entry["slug"] in flagged
        signed.append(sign)
        return f"{title(key)} {_x(entry['score'], lang)}×" + (f" {PUT_SIGN}" if sign else "")

    groups = {"above": [], "level": [], "behind": [], "unmargined": [], "no_score": []}
    for key, entry in cells.items():
        groups[_comparison(entry)].append(key)
    points = []
    for group in ("above", "level", "behind"):
        if not groups[group]:
            continue
        items = _join([scored(key, cells[key]) for key in groups[group]], lang)
        floors = [(key, f) for key in groups[group] if group == "level" and (f := _floor(key, cells[key], lang))]
        floor = words["floor"].format(titles=_join([title(k) for k, _ in floors], lang),
                                      floors=_join([f for _, f in floors], lang)) if floors else ""
        points.append(words[group].format(items=items, floor=floor))
    pool = _pool_point(data, rows, categories, lang)
    if pool:
        points.append(pool)
    minimal = _cells(categories, MINIMAL)
    runners = _runners_clause(rows, lang)
    level = [key for key in groups["behind"] if _comparison(minimal[key]) in ("level", "above")]
    behind = [key for key in groups["behind"] if _comparison(minimal[key]) == "behind"]
    clauses = []
    if level:
        # Above Axum without the stack, the stack costs more than the gap: the gap comes from it.
        template = words["minimal_above" if any(_comparison(minimal[k]) == "above" for k in level) else "minimal_level"]
        clauses.append(template.format(minimal=words["minimal"], layers=words["layers"], runners=runners,
                                       items=_join([scored(k, minimal[k]) for k in level], lang)))
    if behind:
        template = words["minimal_behind_again" if clauses else "minimal_behind"]
        clauses.append(template.format(minimal=words["minimal"], stack=words["stack"],
                                       items=_join([scored(k, minimal[k]) for k in behind], lang)))
    if clauses:
        points.append("; ".join(clauses) + ".")
    if groups["unmargined"]:
        points.append(words["unmargined"].format(
            items=_join([scored(key, cells[key]) for key in groups["unmargined"]], lang)))
    if groups["no_score"]:
        by_status: dict[str, list[str]] = {}
        for key in groups["no_score"]:
            by_status.setdefault((cells[key] or {}).get("status", "not measured"), []).append(title(key))
        statuses = WORDS[lang]["statuses"]
        points.append(words["no_score"].format(items="; ".join(
            words["status_in"].format(status=statuses.get(status, status), titles=_join(titles, lang))
            for status, titles in by_status.items())))
    row = rows[SUBJECT]
    after = (_stat(row, "application.ram_peak_mib") or {}).get("median")
    if after is not None:
        axum = (row.get("paired_baseline") or {}).get("application.ram_peak_mib")
        logins = (data.get("config", {}).get("phase2") or {}).get("sessions", 125)
        points.append(words["logins"].format(logins=logins, after=_ram(after, lang), axum=(
            words["logins_axum"].format(axum=_ram(axum, lang)) if axum is not None else "")))
    stability = ((data.get("rankings") or {}).get("stability") or {}).get("entries", [])
    result = next((e.get("result") for e in stability if e["slug"] == SUBJECT), None)
    if result:
        points.append(words["stability"].format(result=words["results"].get(result, result)))
    if any(signed):
        points.append(words["put"].format(sign=PUT_SIGN))
    return points


def reading_text(data: dict, lang: str = "en") -> str:
    return " ".join(rullst_reading(data, lang))


def reading_or_none(data: dict, lang: str = "en") -> str:
    """The reading, or the sentence that says Rullst as generated has no scores (never empty)."""
    return reading_text(data, lang) or NO_SCORES[lang]


def reading_markdown(data: dict) -> str:
    """The README block: the conclusion as a list, then the reading, the disclosure linked to Authorship."""
    sentences = rullst_reading(data)
    if not sentences:
        return NO_SCORES["en"]
    text = " ".join(sentences).replace(DISCLOSURE, DISCLOSURE[:-1] + " ([Authorship](#authorship)).")
    points = rullst_conclusion(data)
    if not points:
        return text
    return CONCLUSION["en"]["lead"] + "\n\n" + "\n".join(f"- {point}" for point in points) + "\n\n" + text
