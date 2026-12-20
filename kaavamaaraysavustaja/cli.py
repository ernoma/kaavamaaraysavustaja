"""Command line: ``kma convert``, ``kma validate``, ``kma kaava``, ``kma learn`` and ``kma pohjat``.

Examples::

    kma convert work/kooste.txt --kartta 1
    kma convert work/kooste.txt --kartta 1 --linjaus L-03=kappaleittain --ulos work/k1
    kma convert work/kooste.txt --kartta 1 --kielimalli claude --arvio
    kma convert work/kooste.txt --kartta 1 --kielimalli claude --budjetti 3 --asetukset valinnat.yaml
    kma convert work/kooste.txt --kartta 1 --projekti work/k1/kooste.kma.json --asetukset valinnat.yaml
    kma validate work/k1/kooste.kma.json --syke --yksikot u003,u004
    kma learn work/k1/kooste.kma.json work/k2/kooste.kma.json --sanasto work/sanastoehdotukset.yaml
    kma kaava tests/data/kaava_asetukset.yaml --ulos work/kaava [--syke]
    kma kaava yhdista work/a.kma.json work/b.kma.json --ulos work/kaava [--asetukset kaava.yaml] [--syke]
    kma pohjat tee work/kaava/kaava.kma.json --ulos work/pohjat.yaml
    kma pohjat tarkista work/pohjat.yaml [--syke]

Without ``--kielimalli`` (default ``ei``) the conversion is rule-based and needs no SDK.

The module is QGIS-free (it only uses the core, knowledge, exporters and validation).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from kaavamaaraysavustaja import __version__
from kaavamaaraysavustaja.core.model import ConversionProject, SourceDocument

EXIT_OK, EXIT_ERROR, EXIT_USAGE = 0, 1, 2


def _print(*parts: object) -> None:
    text = " ".join(str(p) for p in parts)
    try:
        print(text)
    except UnicodeEncodeError:  # Windows console with a legacy code page
        print(text.encode(sys.stdout.encoding or "ascii", "replace").decode(sys.stdout.encoding or "ascii"))


def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


# --------------------------------------------------------------------------------------
# convert


def cmd_convert(args: argparse.Namespace) -> int:
    from kaavamaaraysavustaja.core import decisions as decision_log
    from kaavamaaraysavustaja.core import edits as edit_log
    from kaavamaaraysavustaja.core.convert import convert_units
    from kaavamaaraysavustaja.core.ingest import parse, select_map
    from kaavamaaraysavustaja.core.policy import (
        PolicyError,
        PolicyLibrary,
        describe_choice,
        load_settings,
        parse_overrides,
    )
    from kaavamaaraysavustaja.exporters import arho_yaml, report, ryhti_json
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    source: Path = args.syote
    if not source.exists():
        _print(f"Syötetiedostoa ei löydy: {source}")
        return EXIT_USAGE
    previous = None
    if args.projekti:
        if not args.projekti.exists():
            _print(f"Muunnosprojektia ei löydy: {args.projekti}")
            return EXIT_USAGE
        previous = ConversionProject.load(args.projekti)
    try:
        settings = load_settings(args.asetukset) if args.asetukset else {"linjaukset": {}}
        overrides = {**settings["linjaukset"], **parse_overrides(args.linjaus)}
        kb = KnowledgeBase.load()
        choices = PolicyLibrary.load(kb.directory / kb.manifest["linjaukset"]).resolve(overrides)
        decisions = decision_log.merge_decisions(
            previous.decisions if previous else [], decision_log.parse_decisions(settings.get("ratkaisut"))
        )
        # The changes of the settings file are made on the user's versions of --projekti (ADR-0022).
        edits = edit_log.parse_edits(kb, settings.get("muokkaukset"))
        versions = list(previous.versions) if previous else []
    except PolicyError as error:
        _print(f"Virhe linjausvalinnoissa: {error}")
        return EXIT_USAGE
    except decision_log.DecisionError as error:
        _print(f"Virhe ratkaisuissa: {error}")
        return EXIT_USAGE
    except edit_log.EditError as error:
        _print(f"Virhe muokkauksissa: {error}")
        return EXIT_USAGE
    llm_name = args.kielimalli or settings.get("kielimalli") or "ei"
    if llm_name not in ("ei", "claude", "mistral"):
        _print(f"Tuntematon kielimalli {llm_name!r}: ei, claude tai mistral.")
        return EXIT_USAGE
    budget_limit = args.budjetti if args.budjetti is not None else settings.get("budjetti", 2.0)
    plan_level = args.kaavataso or settings.get("kaavataso") or "yleiskaava"
    mode = args.tila or settings.get("tila") or "vooka"
    wanted_map = args.kartta or settings.get("kartta")

    data = source.read_bytes()
    result = parse(data.decode("utf-8-sig"))
    try:
        units = select_map(result, str(wanted_map) if wanted_map else None)
    except ValueError as error:
        _print(error)
        return EXIT_USAGE
    if not units:
        _print("Syötteestä ei löytynyt yhtään määräysyksikköä.")
        return EXIT_ERROR
    map_title = units[0].map if wanted_map else None
    name = args.nimi or settings.get("nimi") or (f"{source.stem} – {map_title}" if map_title else source.stem)
    document = SourceDocument(
        id="s1", title=source.name, file=source.name, sha256=hashlib.sha256(data).hexdigest()
    )
    project = convert_units(
        kb,
        units,
        choices,
        plan_level=plan_level,
        mode=mode,
        name=name,
        source=document,
        map_title=map_title,
        decisions=decisions,
        edits=edits,
        versions=versions,
    )
    hybrid_report = None
    if llm_name != "ei":
        outcome = _hybrid(args, settings, kb, project, previous, llm_name, float(budget_limit), decisions)
        if isinstance(outcome, int):
            return outcome
        hybrid_report = outcome

    out: Path = args.ulos or source.parent / f"{source.stem}_muunnos"
    out.mkdir(parents=True, exist_ok=True)
    stem = args.tiedostonimi or source.stem
    paths = {
        "projekti": out / f"{stem}.kma.json",
        "arho": out / f"{stem}.arho.yaml",
        "ryhti": out / f"{stem}.ryhti.json",
        "raportti": out / f"{stem}_raportti.md",
        "csv": out / f"{stem}_raportti.csv",
        "ratkaisupohja": out / f"{stem}_ratkaisut.yaml",
    }
    project.save(paths["projekti"])
    library = arho_yaml.library(
        project, name=args.kirjaston_nimi, include_incomplete=args.myos_keskeneraiset, kb=kb
    )
    paths["arho"].write_text(arho_yaml.dumps(library), encoding="utf-8")
    fragments = ryhti_json.project_fragments(project)
    paths["ryhti"].write_text(json.dumps(fragments, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    paths["raportti"].write_text(report.markdown(project, kb), encoding="utf-8")
    paths["csv"].write_text(report.csv_text(project, kb), encoding="utf-8-sig")
    paths["ratkaisupohja"].write_text(decision_log.template(project), encoding="utf-8")
    if args.html:
        paths["html"] = out / f"{stem}_raportti.html"
        paths["html"].write_text(report.html_text(project, kb), encoding="utf-8")

    s = report.summary(project)
    _print(f"Muunnettu {s['yksikoita']} yksikköä ({map_title or 'kaikki kartat'}), tietopohja {kb.version}.")
    for warning in result.warnings:
        _print(f"  jäsennys: {warning}")
    _print("Linjaukset: " + "; ".join(describe_choice(c) for c in choices))
    _print(
        f"Varmuus: {dict(sorted(s['varmuus'].items()))}; hyväksyttävissä sellaisenaan {s['automaatioehdokkaat']}."
    )
    _print(f"Avoimet tulkintakysymykset: {dict(sorted(s['avoimet'].items())) or 'ei'}")
    if s["ristiriidat"]:
        _print(
            f"Ryhdin ja koodiston ristiriidat (eivät estä vientiä): {dict(sorted(s['ristiriidat'].items()))}; "
            "selitykset raportin luvussa Ryhdin ja koodiston ristiriidat."
        )
    if project.decisions:
        _print(f"Käyttäjän ratkaisuja {len(project.decisions)} (tallennettu projektiin).")
        for warning in project.provenance[0].details.get("ratkaisujen_varoitukset", []):
            _print(f"  ratkaisu: {warning}")
    if project.versions:
        _print(f"Käyttäjän versioita {len(project.versions)} (tallennettu projektiin).")
    for warning in project.provenance[0].details.get("muokkausten_varoitukset", []):
        _print(f"  muokkaus: {warning}")
    if hybrid_report is not None:
        t = hybrid_report.totals()
        _print(
            f"Kielimalli {llm_name}: {t['kutsuja']} kutsua, uudelleenkäytetty {t['uudelleenkaytettyja']}, "
            f"budjetin takia ohitettu {t['budjetin_takia_ohitettuja']}, virheitä {t['virheita']}; "
            f"kustannus {t['kustannus_usd']:.2f} $, tokenit {t['tokenit']}; yhtäpitäviä sääntöjen kanssa "
            f"{t['yhtapitavia']}, hylättyjä lainauksia {t['hylattyja_lainauksia']}."
        )
    _print(f"Tekstin poikkeamat lähteestä (R-19): {s['tekstimuutokset']}")
    _print(
        f"Arho-kirjastossa {len(library.get('plan_regulation_groups', []))} ryhmää"
        + (
            ""
            if args.myos_keskeneraiset
            else " (virheelliset jätetty pois; --myos-keskeneraiset ottaa mukaan)"
        )
    )
    for note in arho_yaml.notes(project, include_incomplete=args.myos_keskeneraiset, kb=kb):
        _print(f"  huomautus: {note}")
    schema_note = _schema_check(kb, fragments)
    _print(
        f"Ryhti-fragmentteja {len(fragments['planRegulationGroups'])} + {len(fragments['generalRegulationGroups'])} "
        f"yleismääräysryhmää; {schema_note}"
    )
    for label, path in paths.items():
        _print(f"  {label}: {path}")
    return EXIT_ERROR if s["tekstimuutokset"] else EXIT_OK


def _hybrid(args, settings, kb, project, previous, llm_name, budget_limit, decisions):
    from kaavamaaraysavustaja.core.hybrid import HybridSettings, estimate_run, reuse_from_project, run_hybrid
    from kaavamaaraysavustaja.core.llm.base import LLMError
    from kaavamaaraysavustaja.core.llm.budget import Budget
    from kaavamaaraysavustaja.core.llm.prompts import PromptSet
    from kaavamaaraysavustaja.core.llm.providers import DEFAULT_MODELS, create_provider

    model = args.malli or settings.get("malli") or DEFAULT_MODELS[llm_name]
    reuse = reuse_from_project(previous, PromptSet.load(kb).label) if previous else {}
    try:
        estimate = estimate_run(kb, project, model, cached=llm_name == "claude", reuse=reuse)
    except KeyError as error:
        _print(f"Kustannusarvio: {error}")
        return EXIT_USAGE
    _print(f"Kustannusarvio: {estimate.describe()}; budjettiraja {budget_limit:.2f} $.")
    if reuse:
        _print(f"Aiemman projektin kielimallivastauksia käytettävissä: {len(reuse)}.")
    if estimate.usd > budget_limit:
        _print("Huom. arvio ylittää budjettirajan: osa yksiköistä jää sääntöpohjaisiksi.")
    if args.arvio:
        _print("Vain arvio (--arvio): kielimallia ei kutsuttu.")
        return EXIT_OK
    try:
        provider = create_provider(llm_name, model)
    except LLMError as error:
        _print(str(error))
        return EXIT_USAGE
    hybrid = HybridSettings(
        provider,
        model,
        Budget(budget_limit),
        quality=args.laatu or settings.get("laatu") or "medium",
        reuse=reuse,
        progress=_print if args.eteneminen else None,
    )
    return run_hybrid(kb, project, hybrid, decisions)


def _schema_check(kb, fragments) -> str:
    from kaavamaaraysavustaja.validation.schema import SchemaValidatorUnavailable, validate_fragments

    try:
        problems = validate_fragments(fragments, kb.load_schema())
    except SchemaValidatorUnavailable as error:
        return f"skeemavalidointi ohitettu ({error})"
    if not problems:
        return "skeemavalidointi: ei virheitä."
    return f"skeemavalidointi: {len(problems)} ryhmässä virheitä: " + "; ".join(
        f"{key}: {errors[0]}" for key, errors in list(problems.items())[:3]
    )


# --------------------------------------------------------------------------------------
# validate


def cmd_validate(args: argparse.Namespace) -> int:
    from kaavamaaraysavustaja.core.rules import RuleEngine
    from kaavamaaraysavustaja.exporters import report, ryhti_json
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    project = ConversionProject.load(args.projekti)
    kb = KnowledgeBase.load()
    if kb.version != project.meta.knowledge_version:
        _print(
            f"Huom. projekti on tehty tietopohjalla {project.meta.knowledge_version}, tarkistetaan tietopohjalla {kb.version}."
        )
    engine = RuleEngine(kb)
    for unit in project.units:
        engine.apply(unit, plan_level=project.meta.plan_level, mode=project.meta.mode)
    s = report.summary(project)
    errors = sum(n for (_, sev), n in s["saannot"].items() if sev == "virhe")
    _print(
        f"Paikallinen sääntötarkistus: {s['yksikoita']} yksikköä, virheitä {errors}, "
        f"tekstin poikkeamia (R-19) {s['tekstimuutokset']}."
    )
    _print_conflicts(kb, project, s)
    fragments = ryhti_json.project_fragments(project)
    _print(_schema_check(kb, fragments))
    if not args.syke:
        return EXIT_ERROR if s["tekstimuutokset"] else EXIT_OK
    return _syke(args, project, kb)


def _print_conflicts(kb, project: ConversionProject, s: dict) -> None:
    """Ryhti–code list conflicts apart from the rule results (ADR-0024)."""
    from kaavamaaraysavustaja.core import conflicts

    total = sum(s["ristiriidat"].values())
    if not total:
        _print("Ryhdin ja koodiston ristiriidat: ei.")
        return
    _print(
        f"Ryhdin ja koodiston ristiriidat: {total} (eivät ole virheitä eivätkä estä vientiä; Ryhti hyväksyy, "
        "koodisto rajaa pois):"
    )
    for unit in project.units:
        for view in conflicts.views(kb, unit.proposal):
            _print(f"  {unit.id} {unit.heading or ''}: {view.line()}".rstrip())


def _syke(args: argparse.Namespace, project: ConversionProject, kb) -> int:
    from kaavamaaraysavustaja.core.conflicts import compare_with_syke
    from kaavamaaraysavustaja.exporters import ryhti_json
    from kaavamaaraysavustaja.exporters.report import is_automatable
    from kaavamaaraysavustaja.validation.syke_public_api import ENV_KEYS, SykeError, api_key, validate_plan

    key = api_key(args.ymparisto)
    if not key:
        _print(f"Syke: aseta API-avain ympäristömuuttujaan {ENV_KEYS[args.ymparisto]}.")
        return EXIT_USAGE
    units = ryhti_json.exported_units(project)
    if args.yksikot:
        wanted = {u.strip() for u in args.yksikot.split(",")}
        units = [u for u in units if u.id in wanted]
    elif not args.kaikki:
        units = [u for u in units if is_automatable(u.proposal)][: args.ryhmat]
    if not units:
        _print("Ei validoitavia ryhmiä.")
        return EXIT_USAGE
    log = []
    failures = 0
    for unit in units:
        plan = ryhti_json.synthetic_plan([unit.proposal], name=f"{project.meta.title}/{unit.id}")
        try:
            result = validate_plan(
                plan, key=key, plan_type=args.kaavalaji, area=args.kunta, env=args.ymparisto
            )
        except SykeError as error:
            _print(f"Syke: {error}")
            return EXIT_ERROR
        relevant = result.regulation_findings()
        state = "OK" if result.status == 200 else f"HTTP {result.status}"
        _print(
            f"{unit.id} {unit.proposal.title.get('fin')}: {state}, määräystason havaintoja {len(relevant)}"
            f" (kaavatason havaintoja suodatettu {len(result.findings) - len(relevant)})"
        )
        for finding in relevant:
            message = kb.ryhti_message(finding.rule) or finding.message
            _print(f"    {finding.rule}: {message}")
        title = unit.proposal.title.get("fin", "")
        comparison = compare_with_syke(kb, unit.proposal, relevant, result.status, title=title)
        _print("  Syke ja paikallinen tarkistus:")
        for line in comparison.lines():
            _print(f"    {line}")
        for draft in (d.suggestion for d in comparison.unknown if d.suggestion):
            _print("    Ehdotus ristiriitaluetteloon (täydennä ja tarkista):")
            _print("\n".join(f"      {row}" for row in draft.splitlines()))
        failures += bool(relevant) or result.status not in (200, 422)
        log.append(
            {
                "yksikko": unit.id,
                "otsikko": unit.proposal.title.get("fin"),
                "http": result.status,
                "havainnot": [
                    {"saanto": f.rule, "viesti": f.message, "kaavataso": f.plan_level}
                    for f in result.findings
                ],
                "vertailu": comparison.lines(),
                "samaa_mielta": comparison.agrees,
            }
        )
    if args.tallenna:
        args.tallenna.write_text(
            json.dumps(
                {
                    "ymparisto": args.ymparisto,
                    "kaavalaji": args.kaavalaji,
                    "kunta": args.kunta,
                    "tulokset": log,
                },
                ensure_ascii=False,
                indent=1,
            )
            + "\n",
            encoding="utf-8",
        )
        _print(f"Tulokset tallennettu: {args.tallenna}")
    return EXIT_ERROR if failures else EXIT_OK


# --------------------------------------------------------------------------------------
# kaava (ADR-0025): the whole plan from GeoPackage layers


def cmd_kaava(args: argparse.Namespace) -> int:
    from kaavamaaraysavustaja.core import plan as plan_log
    from kaavamaaraysavustaja.core.workflow import file_stem
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    if not args.asetukset.exists():
        _print(f"Asetustiedostoa ei löydy: {args.asetukset}")
        return EXIT_USAGE
    kb = KnowledgeBase.load()
    try:
        settings = plan_log.load_settings(args.asetukset)
        data = plan_log.read_sources(settings)
        result = plan_log.build(kb, settings, data)
    except plan_log.PlanError as error:
        _print(f"Virhe: {error}")
        return EXIT_USAGE
    project, info = result.project, result.project.plan
    stem = plan_log.theme_extract_stem(project, args.tiedostonimi or file_stem(info.name))
    out: Path = args.ulos or (Path(settings.out) if settings.out else args.asetukset.parent / f"{stem}_kaava")
    return _write_plan(args, kb, result, out, stem)


def _write_plan(args: argparse.Namespace, kb, result, out: Path, stem: str) -> int:
    """The files of a plan (project, Ryhti JSON, report), the summary and the checks."""
    from kaavamaaraysavustaja.core import geometry
    from kaavamaaraysavustaja.core import plan as plan_log
    from kaavamaaraysavustaja.core.rules.plan_checks import PlanRuleEngine, blocking
    from kaavamaaraysavustaja.exporters import report, ryhti_plan

    project, info = result.project, result.project.plan
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        "projekti": out / f"{stem}.kma.json",
        "ryhti": out / f"{stem}.ryhti.json",
        "raportti": out / f"{stem}_raportti.md",
    }
    plan = ryhti_plan.plan_json(kb, project)
    plan_results = PlanRuleEngine(kb).check(project)
    project.save(paths["projekti"])
    paths["ryhti"].write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    paths["raportti"].write_text(
        ryhti_plan.report_markdown(kb, project, plan_results, result.notes) + report.markdown(project, kb),
        encoding="utf-8",
    )

    code = kb.index.by_uri(info.plan_type.uri)
    groups = len(plan["planRegulationGroups"])
    _print(
        f"Kaava {info.name} ({info.number or '–'}): {code.name.get('fi')} ({code.value}), mittakaava 1:{info.scale}, "
        f"tietopohja {kb.version}."
    )
    _print(
        f"Kaavakohteita {len(plan['planObjects'])}, kaavamääräysryhmiä {groups}, yleismääräysryhmiä "
        f"{len(plan.get('generalRegulationGroups') or [])} ({len(project.units)} määräysyksiköstä)."
    )
    _print(
        f"Koordinaattijärjestelmä EPSG:{info.srid} (lähdetason). Komentorivi ei muunna koordinaatteja eikä "
        "tarkista geometriaa: koordinaattijärjestelmän vaihto (esim. 3067 Arhoa varten) sekä aluevarausten "
        "peittävyys, päällekkäisyys, rajan ylitykset ja kelvollisuus (R-32–R-35) tarkistetaan QGISissa; "
        "komentorivillä ne jäävät Syken validoinnin (--syke) tarkistettaviksi. Komentorivi ei korjaa geometrioita."
    )
    note = geometry.cover_note(kb, project)
    if note:
        _print(f"  {note}")
    for note in [*result.notes, *geometry.export_objects(kb, project)[1]]:
        _print(f"  avustaja: {note}")
    source = project.plan_source
    if plan_log.is_theme_extract(project):
        _print("Teeman Ryhti-JSON (teemaprojekti): tarkistusta varten, ei toimitettavaksi.")
    if source is not None and source.themes:
        from kaavamaaraysavustaja.core import themes

        copies = themes.source_count(project) - len(project.features)
        coded = sum(1 for t in source.themes if t.national_themes)
        _print(
            f"Teemoja {len(source.themes)} (kansallinen kaavoitusteema {coded} teemalla), pääteema "
            f"{source.main_theme_used or '–'}; kopioita yhdistetty {copies}, lähdekohteita "
            f"{themes.source_count(project)}."
        )
    for note in result.data_notes:
        _print(f"  aineisto: {note}")
    s = report.summary(project)
    group_errors = [
        (u, r)
        for u in project.units
        if u.proposal and u.duplicates_of is None
        for r in u.proposal.results("virhe")
    ]
    _print(
        f"Ryhmien sääntötarkistus: virheitä {len(group_errors)}, tekstin poikkeamia (R-19) {s['tekstimuutokset']}."
    )
    for unit, finding in group_errors:
        _print(f"  virhe {finding.rule_id} {unit.id} {unit.heading}: {finding.message}")
    _print(f"Avoimet tulkintakysymykset: {dict(sorted(s['avoimet'].items())) or 'ei'}")
    for unit in project.units:
        for question in unit.proposal.open_questions() if unit.proposal else []:
            if question.kind == plan_log.MERGE_QUESTION:
                _print(f"  {question.id}: {question.question}. {question.basis}")
    _print_conflicts(kb, project, s)
    errors = blocking(plan_results)
    _print(f"Kaavan sääntötarkistus: virheitä {len(errors)}.")
    labels = {"virhe": "virhe", "varoitus": "varoitus", "huomio": "huomio", "arho": "Arho-huomio"}
    for item in plan_results:
        _print(f"  {labels.get(item.severity, item.severity)} {item.rule_id} ({item.target}): {item.message}")
    schema_errors = _plan_schema_check(kb, plan)
    for label, path in paths.items():
        _print(f"  {label}: {path}")
    failed = bool(errors or group_errors or s["tekstimuutokset"] or schema_errors)
    if args.syke:
        failed |= _syke_plan(args, plan, project, kb)
    return EXIT_ERROR if failed else EXIT_OK


def cmd_kaava_yhdista(args: argparse.Namespace) -> int:
    """``kma kaava yhdista a.kma.json b.kma.json … --ulos kansio``: theme projects merged into one
    plan (ADR-0028 part T3). The settings give the plan information, the main theme, the theme
    order and the answers to the merger's questions (``ratkaisut``: KY and KT by title and file)."""
    from kaavamaaraysavustaja.core import merge
    from kaavamaaraysavustaja.core import plan as plan_log
    from kaavamaaraysavustaja.core.model import themes_of
    from kaavamaaraysavustaja.core.workflow import file_stem
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    kb = KnowledgeBase.load()
    settings = None
    try:
        if args.asetukset is not None:
            settings = plan_log.settings_from_yaml(args.asetukset)
        items = merge.load_theme_projects(args.projektit)
        check = merge.check_projects(kb, items)
        _print(f"Teemaprojekteja {len(items)}:")
        for row in check.rows:
            _print(
                f"  {row.file}: teemat {row.themes}; ryhmiä {row.groups}, kohteita {row.features}; tallennettu "
                f"{row.saved}; {row.versions}"
            )
        result = merge.merge_projects(
            kb,
            items,
            plan_values_given=(settings.plan or None) if settings else None,
            main_theme=settings.source.main_theme if settings else "",
            decisions=settings.decisions if settings else None,
            overrides=settings.overrides if settings else None,
            letter_codes=settings.letter_codes if settings else None,
            theme_order=[t.name for t in themes_of(settings.source) if t.name] if settings else None,
        )
    except plan_log.PlanError as error:
        _print(f"Virhe: {error}")
        return EXIT_USAGE
    for note in result.check.notes:
        _print(f"  yhdistäminen: {note}")
    for question in result.questions:
        if question.answer is not None:
            _print(f"  {question.question}: valittu {question.answer}.")
        else:
            options = "; ".join(f"{o.id}: {o.consequence}" for o in question.options)
            _print(
                f"  AVOIN {question.question}: käytetään oletusta {question.recommendation}. Vaihtoehdot: {options}. "
                f"Ratkaise asetuksissa: ratkaisut: - {{tyyppi: {question.kind}, otsikko: …, valinta: <tiedosto>}}"
            )
    for note in result.stale:
        _print(f"  {note}")
    project = result.project
    stem = args.tiedostonimi or file_stem(project.plan.name)
    out: Path = args.ulos or (Path(settings.out) if settings and settings.out else Path(f"{stem}_kaava"))
    return _write_plan(args, kb, result.result, out, stem)


def _plan_schema_check(kb, plan) -> list[str]:
    from kaavamaaraysavustaja.validation.schema import SchemaValidatorUnavailable, validate_plan

    try:
        errors = validate_plan(plan, kb.load_schema())
    except SchemaValidatorUnavailable as error:
        _print(f"Skeema (Plan): ohitettu ({error}).")
        return []
    if not errors:
        _print("Skeema (Plan): ei virheitä.")
    else:
        _print(f"Skeema (Plan): {len(errors)} virhettä: " + "; ".join(errors[:5]))
    return errors


def _syke_plan(args: argparse.Namespace, plan: dict, project, kb) -> bool:
    """The whole plan to Syke's validation (no filtering: geometries are real), the findings
    mapped to the layer and feature (plan 4C chapter 4). True = failed."""
    from kaavamaaraysavustaja.core import geometry
    from kaavamaaraysavustaja.validation.syke_public_api import ENV_KEYS, SykeError, api_key, validate_plan

    info = project.plan

    key = api_key(args.ymparisto)
    if not key:
        _print(f"Syke: aseta API-avain ympäristömuuttujaan {ENV_KEYS[args.ymparisto]}.")
        return True
    plan_type = info.plan_type.uri.rsplit("/", 1)[-1]
    try:
        result = validate_plan(plan, key=key, plan_type=plan_type, area=info.municipality, env=args.ymparisto)
    except SykeError as error:
        _print(f"Syke: {error}")
        return True
    _print(
        f"Syke ({args.ymparisto}, kaavalaji {plan_type}): HTTP {result.status}, havaintoja {len(result.findings)}."
    )
    for issue in geometry.syke_issues(kb, project, plan, result.findings):
        rule = f"{issue.rule_id} " if issue.rule_id.startswith("R-") else ""
        _print(f"  {rule}({issue.target}): {issue.message} [Ryhti {', '.join(issue.ryhti)}]")
    if args.tallenna:
        args.tallenna.write_text(
            json.dumps({"http": result.status, "vastaus": result.body}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )
        _print(f"Syken vastaus tallennettu: {args.tallenna}")
    return not result.ok or bool(result.findings)


# --------------------------------------------------------------------------------------
# learn (vaihe C, ADR-0023)


def cmd_learn(args: argparse.Namespace) -> int:
    """The user's corrections back to the conversion: the metric, vocabulary suggestions and the
    proposal for the approved conversions of one or more projects."""
    from kaavamaaraysavustaja.core import approved, learning
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    kb = KnowledgeBase.load()
    projects = []
    for path in args.projektit:
        if not path.exists():
            _print(f"Projektia ei löydy: {path}")
            return EXIT_USAGE
        projects.append(ConversionProject.load(path))
    total = learning.Metrics()
    for project in projects:
        total.add(learning.metrics(kb, project))
    _print(f"Muunnosprojekteja {len(projects)}, tietopohja {kb.version}.")
    for line in learning.metrics_lines(total):
        _print(line)
    suggestions = learning.vocabulary_suggestions(kb, projects, minimum=args.vahintaan)
    _print("")
    _print(
        f"Ehdotukset sanastoon (toistuvat korjaukset, vähintään {args.vahintaan} ryhmässä): {len(suggestions)}"
    )
    for s in suggestions:
        _print(f"- {s.text} (sanasto: {s.section}; yksiköt {', '.join(s.units)})")
    if args.sanasto and suggestions:
        args.sanasto.write_text(learning.suggestions_yaml(suggestions), encoding="utf-8")
        _print(f"  sanastoehdotukset: {args.sanasto}")
    text, found = approved.proposal_document(kb, projects)
    _print("")
    _print(f"Ehdotus hyväksytyiksi muunnoksiksi: {found.count} ryhmää.")
    for line in found.left_out:
        _print(f"  ei ehdoteta: {line}")
    if found.count:
        out = args.ulos or args.projektit[0].with_name(
            args.projektit[0].name.removesuffix(".kma.json") + "_hyvaksyttavat.yaml"
        )
        out.write_text(text, encoding="utf-8")
        _print(f"  ehdotus: {out}")
        _print(
            "  Linjauksista vastaava hyväksyy: python tools/approve_conversions.py "
            f"{out} --hyvaksyja <yksikkö tai rooli>"
        )
    return EXIT_OK


# --------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------
# pohjat (ADR-0026): plan object templates in Arho's format


def cmd_pohjat_tee(args: argparse.Namespace) -> int:
    from kaavamaaraysavustaja.core import templates
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    if not args.projekti.exists():
        _print(f"Muunnosprojektia ei löydy: {args.projekti}")
        return EXIT_USAGE
    kb = KnowledgeBase.load()
    project = ConversionProject.load(args.projekti)
    library = templates.library_from_project(
        kb, project, name=args.nimi, include_incomplete=args.myos_keskeneraiset
    )
    out: Path = args.ulos or args.projekti.with_name(
        args.projekti.name.removesuffix(".kma.json") + "_pohjat.yaml"
    )
    for note in library.notes:
        _print(f"  {note}")
    try:
        result = templates.save_library(
            kb,
            library,
            out,
            include_incomplete=args.myos_keskeneraiset,
            overwrite=args.korvaa,
            plan_level=project.meta.plan_level,
        )
    except templates.TemplateError as error:
        _print(f"Virhe: {error}")
        return EXIT_USAGE
    _print(
        f"Kaavakohdepohjia {len(result.saved)} tallennettu kirjastoon {result.path} (versio {result.version}, "
        f"tietopohja {kb.version})."
    )
    for template, reasons in result.left_out:
        _print(f"  jätetty pois: {template.label}: {'; '.join(reasons)}")
    _print("Lisää kirjasto Arhossa: Hallitse kirjastoja → Kaavakohdepohjat.")
    return EXIT_OK


def cmd_pohjat_tarkista(args: argparse.Namespace) -> int:
    from kaavamaaraysavustaja.core import arho_library, templates
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    kb = KnowledgeBase.load()
    try:
        library = templates.load_library(kb, args.kirjasto)
    except arho_library.LibraryError as error:
        _print(f"Virhe: {error}")
        return EXIT_USAGE
    checks = templates.check_library(kb, library, plan_level=args.kaavataso)
    _print(
        f"Kirjasto {library.name} (versio {library.version or '–'}): pohjia {len(library.templates)}, "
        f"tietopohja {kb.version}, kaavataso {args.kaavataso}."
    )
    for line in templates.check_lines(checks):
        _print(line)
    blocked = [c for c in checks if c.blocking]
    errors = [c for c in checks if c.errors]
    _print(
        f"Yhteenveto: tallennusta estää {len(blocked)} pohjaa (tuntematon koodi tai kohdetaso), "
        f"sääntövirheitä {len(errors)} pohjassa."
    )
    status = EXIT_ERROR if blocked or errors else EXIT_OK
    if args.syke:
        status = max(status, _pohjat_syke(args, kb, library))
    return status


def _pohjat_syke(args: argparse.Namespace, kb, library) -> int:
    from kaavamaaraysavustaja.core import templates
    from kaavamaaraysavustaja.validation.syke_public_api import ENV_KEYS, SykeError, api_key, validate_plan

    key = api_key(args.ymparisto)
    if not key:
        _print(f"Syke: aseta API-avain ympäristömuuttujaan {ENV_KEYS[args.ymparisto]}.")
        return EXIT_USAGE
    plan = templates.synthetic_plan(kb, library.templates, name=library.name)
    try:
        result = validate_plan(plan, key=key, plan_type=args.kaavalaji, area=args.kunta, env=args.ymparisto)
    except SykeError as error:
        _print(f"Syke: {error}")
        return EXIT_ERROR
    _print(f"Syke ({args.ymparisto}): HTTP {result.status}, havaintoja {len(result.findings)}.")
    for finding in result.findings:
        _print(f"  {finding.rule}: {kb.ryhti_message(finding.rule) or finding.message}")
    if args.tallenna:
        body = {"ymparisto": args.ymparisto, "http": result.status, "vastaus": result.body, "kaava": plan}
        args.tallenna.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        _print(f"Vastaus tallennettu: {args.tallenna}")
    return EXIT_OK if result.status == 200 and not result.findings else EXIT_ERROR


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="kma", description="Kaavamääräysavustaja: sääntöpohjainen muunnos ja validointi"
    )
    p.add_argument("--version", action="version", version=f"kma {__version__}")
    sub = p.add_subparsers(dest="komento", required=True)

    c = sub.add_parser("convert", help="muunna tekstisyöte kaavamääräysryhmiksi")
    c.add_argument("syote", type=Path, help="tekstitiedosto (tools/extract_pdf_text.py tai käsin)")
    c.add_argument("--kartta", help="kartan tunnus (1, 1a) tai osa nimestä; oletus kaikki")
    c.add_argument("--ulos", type=Path, help="tuloskansio (oletus <syöte>_muunnos)")
    c.add_argument("--tiedostonimi", help="tulostiedostojen nimen alku (oletus syötteen nimi)")
    c.add_argument("--nimi", help="muunnoksen nimi raportissa ja kirjastossa")
    c.add_argument("--kirjaston-nimi", help="Arho-kirjaston nimi")
    c.add_argument("--kaavataso", choices=["yleiskaava", "asemakaava", "maakuntakaava"])
    c.add_argument("--tila", choices=["vooka", "laadinta"])
    c.add_argument(
        "--linjaus", action="append", metavar="L-0n=VAIHTOEHTO", help="linjausvalinta (toistettavissa)"
    )
    c.add_argument(
        "--asetukset", type=Path, help="asetustiedosto (YAML, ADR-0010): linjaukset, ratkaisut ym."
    )
    c.add_argument(
        "--kielimalli",
        choices=["ei", "claude", "mistral"],
        help="kielimalli epävarmoille yksiköille (oletus ei: sääntöpohjainen, ei SDK:ita)",
    )
    c.add_argument("--malli", help="mallin tunnus (oletus claude-opus-5-5 / mistral-large-latest)")
    c.add_argument("--budjetti", type=float, help="ajon budjettiraja dollareina (oletus 2.00)")
    c.add_argument(
        "--laatu", choices=["low", "medium", "high"], help="laatutaso (Claude effort, oletus medium)"
    )
    c.add_argument("--arvio", action="store_true", help="näytä kustannusarvio kutsumatta kielimallia")
    c.add_argument(
        "--projekti",
        type=Path,
        help="aiempi muunnosprojekti (*.kma.json): ratkaisut ja kielimallivastaukset säilyvät uudelleenajossa",
    )
    c.add_argument("--eteneminen", action="store_true", help="näytä kielimalliajon eteneminen yksiköittäin")
    c.add_argument("--html", action="store_true", help="tee myös HTML-raportti")
    c.add_argument(
        "--myos-keskeneraiset", action="store_true", help="vie myös virheelliset ryhmät Arho-kirjastoon"
    )
    c.set_defaults(func=cmd_convert)

    v = sub.add_parser("validate", help="tarkista muunnosprojekti (säännöt, skeema, valinnaisesti Syke)")
    v.add_argument("projekti", type=Path, help="*.kma.json")
    v.add_argument(
        "--syke", action="store_true", help="validoi myös Syken julkisella rajapinnalla (verkko, avain)"
    )
    v.add_argument("--ymparisto", choices=["test", "prod"], default="test")
    v.add_argument("--yksikot", help="validoitavat yksiköt pilkulla eroteltuina, esim. u003,u004")
    v.add_argument("--ryhmat", type=int, default=5, help="validoitavien ryhmien enimmäismäärä (oletus 5)")
    v.add_argument("--kaikki", action="store_true", help="validoi kaikki ryhmät")
    v.add_argument("--kaavalaji", default="21", help="RY_Kaavalaji-koodi (oletus 21 yleiskaava)")
    v.add_argument("--kunta", default="837", help="kuntakoodi (oletus 837 Tampere)")
    v.add_argument("--tallenna", type=Path, help="tallenna Syken tulokset JSON-tiedostoon")
    v.set_defaults(func=cmd_validate)

    k = sub.add_parser(
        "kaava",
        help="koko kaavasuunnitelma GeoPackage-tasoista Ryhti-JSONiksi (aluerajaus, kaavakohteet, ryhmät)",
    )
    k.add_argument("asetukset", type=Path, help="asetustiedosto (YAML): aluerajaus, kohdetasot, kaava")
    k.add_argument("--ulos", type=Path, help="tuloskansio (oletus asetuksista tai <kaavan nimi>_kaava)")
    k.add_argument("--tiedostonimi", help="tulostiedostojen nimen alku (oletus kaavan nimi)")
    k.add_argument("--syke", action="store_true", help="validoi kaava Syken julkisella rajapinnalla (avain)")
    k.add_argument("--ymparisto", choices=["test", "prod"], default="test")
    k.add_argument("--tallenna", type=Path, help="tallenna Syken vastaus JSON-tiedostoon")
    k.set_defaults(func=cmd_kaava)

    # ``kma kaava yhdista …`` (ADR-0028 part T3); main() routes it here.
    y = sub.add_parser(
        "kaava-yhdista",
        help="yhdistä teemaprojektit (*.kma.json) yhdeksi kaavaksi; kirjoitetaan myös: kma kaava yhdista …",
    )
    y.add_argument("projektit", type=Path, nargs="+", help="teemaprojektit (*.kma.json)")
    y.add_argument("--ulos", type=Path, help="tuloskansio (oletus asetuksista tai <kaavan nimi>_kaava)")
    y.add_argument(
        "--asetukset",
        type=Path,
        help="asetustiedosto (YAML): kaavan tiedot (kaava), pääteema, teemojen järjestys ja ratkaisut (KY, KT)",
    )
    y.add_argument("--tiedostonimi", help="tulostiedostojen nimen alku (oletus kaavan nimi)")
    y.add_argument("--syke", action="store_true", help="validoi kaava Syken julkisella rajapinnalla (avain)")
    y.add_argument("--ymparisto", choices=["test", "prod"], default="test")
    y.add_argument("--tallenna", type=Path, help="tallenna Syken vastaus JSON-tiedostoon")
    y.set_defaults(func=cmd_kaava_yhdista)

    learn = sub.add_parser(
        "learn",
        help="kokoa muokkauksista mittari, sanastoehdotukset ja ehdotus hyväksytyiksi muunnoksiksi",
    )
    learn.add_argument("projektit", type=Path, nargs="+", help="*.kma.json (yksi tai useampi)")
    learn.add_argument(
        "--ulos", type=Path, help="ehdotus hyväksytyiksi muunnoksiksi (oletus <projekti>_hyvaksyttavat.yaml)"
    )
    learn.add_argument("--sanasto", type=Path, help="kirjoita sanastoehdotukset YAML-tiedostoon")
    learn.add_argument(
        "--vahintaan",
        type=int,
        default=2,
        help="korjaus on toistuva, kun se on tehty vähintään näin moneen ryhmään (oletus 2)",
    )
    learn.set_defaults(func=cmd_learn)

    pohjat = sub.add_parser("pohjat", help="kaavakohdepohjat Arhon kirjastomuodossa (ADR-0026)")
    pohjat_sub = pohjat.add_subparsers(dest="pohjakomento", required=True)
    tee = pohjat_sub.add_parser(
        "tee", help="kaavakohdepohjat muunnoksesta: pohja kutakin kohdetyyppiä ja ryhmää kohden"
    )
    tee.add_argument("projekti", type=Path, help="*.kma.json (tekstimuunnos tai kma kaava)")
    tee.add_argument("--ulos", type=Path, help="kirjastotiedosto (oletus <projekti>_pohjat.yaml)")
    tee.add_argument("--nimi", help="kirjaston nimi (oletus <kaava> (kaavakohdepohjat))")
    tee.add_argument(
        "--myos-keskeneraiset",
        action="store_true",
        help="tallenna myös pohjat, joiden ryhmissä on sääntövirheitä",
    )
    tee.add_argument("--korvaa", action="store_true", help="korvaa olemassa oleva tiedosto")
    tee.set_defaults(func=cmd_pohjat_tee)
    tarkista = pohjat_sub.add_parser("tarkista", help="lue ja tarkista kaavakohdepohjakirjasto")
    tarkista.add_argument("kirjasto", type=Path, help="Arhon kaavakohdepohjakirjasto (YAML)")
    tarkista.add_argument(
        "--kaavataso", choices=["yleiskaava", "asemakaava", "maakuntakaava"], default="yleiskaava"
    )
    tarkista.add_argument(
        "--syke", action="store_true", help="validoi pohjat synteettisenä kaavana Syken rajapinnalla"
    )
    tarkista.add_argument("--ymparisto", choices=["test", "prod"], default="test")
    tarkista.add_argument("--kaavalaji", default="21", help="RY_Kaavalaji-koodi (oletus 21 yleiskaava)")
    tarkista.add_argument("--kunta", default="837", help="kuntakoodi (oletus 837 Tampere)")
    tarkista.add_argument("--tallenna", type=Path, help="tallenna Syken vastaus ja kaava JSON-tiedostoon")
    tarkista.set_defaults(func=cmd_pohjat_tarkista)
    return p


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:2] == ["kaava", "yhdista"]:
        argv = ["kaava-yhdista", *argv[2:]]
    args = parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
