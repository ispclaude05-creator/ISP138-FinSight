"""Knowledge base, phase 1-2: the schemas enforce the verification rules, and the source registry (the acquisition
manifest) is valid and in step with ACQUISITION.md. The entries below are synthetic test values, not financial facts."""
import copy
import json
import sys
from pathlib import Path

import pytest

jsonschema = pytest.importorskip("jsonschema")   # dev/test only; the runtime loader (phase 3) will not need it
from referencing import Registry, Resource

KB = Path(__file__).resolve().parents[1] / "knowledge"
SCHEMAS = {p.name: json.loads(p.read_text()) for p in (KB / "schema").glob("*.json")}
REGISTRY = Registry().with_resources((name, Resource.from_contents(s)) for name, s in SCHEMAS.items())


def errors(schema, doc):
    v = jsonschema.Draft202012Validator(SCHEMAS[schema], registry=REGISTRY)
    return sorted(e.message for e in v.iter_errors(doc))


FACT = {
    "id": "test.synthetic_limit", "category": "deposit_insurance_protection", "label": "Synthetic test limit",
    "rule": "A synthetic rule used only by this test.", "value": 12345, "unit": "INR", "qualifier": None, "attributes": {}, "interpretation": None,
    "source": {"source_id": "test-source", "url": "https://example.gov.in/test.pdf", "authority": "DICGC", "title": "Test document",
               "publication_date": None, "page": "1", "section": "Para 1", "quote": "A synthetic quotation for tests."},
    "applies": {"basis": "effective_date_stated", "from": "2026-01-01", "to": None, "financial_years": [], "assessment_years": [], "tax_regime": None, "conditions": None},
    "corroborated_by": [], "scope": {"restricted_to": None, "not_for": []}, "cross_check": None,
    "retrieved_on": "2026-12-23", "review_by": "2027-12-23", "status": "DRAFT",
    "verification": {"prepared_by": "Claude (draft)", "prepared_on": "2026-12-23", "verified_by": None, "verified_on": None, "reviewer_notes": None},
    "supersedes": [], "superseded_by": None,
}


def with_(doc, **changes):
    d = copy.deepcopy(doc)
    for path, value in changes.items():
        *parents, last = path.split("__")
        t = d
        for p in parents:
            t = t[p]
        t[last] = value
    return d


def test_schemas_are_valid_json_schema():
    for name, s in SCHEMAS.items():
        jsonschema.Draft202012Validator.check_schema(s)


def test_a_draft_fact_is_valid():
    assert errors("fact.schema.json", FACT) == []


def test_draft_cannot_carry_a_verifier():
    assert errors("fact.schema.json", with_(FACT, verification__verified_by="A Person"))


def test_only_a_named_human_can_verify():
    human = with_(FACT, status="VERIFIED", verification__verified_by="Priya Shah", verification__verified_on="2026-12-30")
    assert errors("fact.schema.json", human) == []
    for who in ("Claude (draft)", "claude", "AI reviewer", "auto-check bot", None):
        assert errors("fact.schema.json", with_(human, verification__verified_by=who)), who
    assert errors("fact.schema.json", with_(human, verification__verified_on=None))


def test_every_fact_needs_a_quote_page_section_and_period():
    assert errors("fact.schema.json", with_(FACT, source__quote=""))
    assert errors("fact.schema.json", with_(FACT, source__section=""))
    assert errors("fact.schema.json", with_(FACT, source__url="http://insecure.example"))
    no_period = with_(FACT, applies__from=None, applies__financial_years=[])
    assert errors("fact.schema.json", no_period)
    assert errors("fact.schema.json", with_(no_period, applies__basis="period_stated", applies__financial_years=["2025-26"])) == []
    assert errors("fact.schema.json", with_(no_period, applies__basis="period_stated", applies__assessment_years=["2026-27"])) == []
    assert errors("fact.schema.json", with_(no_period, applies__basis="stated_as_current_on_retrieval")) == []
    assert errors("fact.schema.json", with_(FACT, applies__basis="stated_as_current_on_retrieval"))   # no invented start date
    assert errors("fact.schema.json", with_(FACT, applies__financial_years=["FY25"]))


def test_superseded_must_name_its_replacement():
    assert errors("fact.schema.json", with_(FACT, status="SUPERSEDED"))
    assert errors("fact.schema.json", with_(FACT, status="SUPERSEDED", superseded_by="test.newer_limit")) == []


def test_passage_front_matter_follows_the_same_rules():
    p = {k: FACT[k] for k in ("id", "category", "applies", "corroborated_by", "scope", "cross_check", "retrieved_on", "review_by", "status", "verification", "supersedes", "superseded_by")}
    p.update(title="What a synthetic test is", topics=["definition"], keywords=[], language="en", sources=[FACT["source"]], fact_ids=[])
    assert errors("passage.schema.json", p) == []
    assert errors("passage.schema.json", with_(p, sources=[]))
    assert errors("passage.schema.json", with_(p, status="VERIFIED", verification__verified_by="Claude", verification__verified_on="2026-12-30"))


def test_the_source_registry_is_valid_and_nothing_is_verified():
    import hashlib
    from urllib.parse import urlparse
    sources = json.loads((KB / "sources.json").read_text())
    for s in sources:
        assert errors("source.schema.json", s) == [], s["id"]
        a = s["acquisition"]
        assert s["verification"] == {"status": "DRAFT", "verified_by": None, "verified_on": None}, s["id"]   # humans verify, later
        assert a["url_confirmed"] == bool(a["url_checked_on"]) and (a["url"] or not a["url_confirmed"]), s["id"]
        if a["url"]:   # on the authority's own domain (NPS Trust was established by PFRDA)
            host, site = urlparse(a["url"]).hostname, urlparse(a["official_site"]).hostname.removeprefix("www.")
            assert host.endswith(site) or host == "npstrust.org.in", s["id"]
        if s["publication_date"]:   # only dates read off an official page or document
            assert a["url_confirmed"], s["id"]
        if a["status"] == "obtained":   # archived copy matches its recorded hash
            f = KB / "sources" / "files" / a["file"]
            assert hashlib.sha256(f.read_bytes()).hexdigest() == a["sha256"], s["id"]
            assert a["access_check"]["result"] == "ok" and s["validation"]["official"] is True, s["id"]
            assert f.stat().st_size == a["access_check"]["bytes"], s["id"]   # not a truncated download
        else:
            assert (a["file"], a["sha256"], a["retrieved_on"]) == (None, None, None), s["id"]
    assert len({s["id"] for s in sources}) == len(sources)
    rows = sorted(s["origin"]["row"] for s in sources if s["origin"] and s["origin"]["row"])
    assert rows == list(range(1, 24))   # every row of the team register is in the registry, once
    stored = {p.name for p in (KB / "sources" / "files").iterdir() if p.name != ".gitkeep"}
    assert stored == {s["acquisition"]["file"] for s in sources if s["acquisition"]["file"]}   # no stray or missing files
    cats = {c for s in sources for c in s["categories"]}
    assert cats == set(SCHEMAS["common.schema.json"]["$defs"]["category"]["enum"])


def test_a_source_cannot_be_verified_by_an_ai():
    s = copy.deepcopy(json.loads((KB / "sources.json").read_text())[0])
    s["verification"] = {"status": "VERIFIED", "verified_by": "Claude", "verified_on": "2026-12-30"}
    assert errors("source.schema.json", s)
    s["verification"]["verified_by"] = "Priya Shah"
    assert errors("source.schema.json", s) == []
    s["verification"] = {"status": "DRAFT", "verified_by": "Priya Shah", "verified_on": None}
    assert errors("source.schema.json", s)


def test_an_obtained_source_must_record_where_and_when():
    s = copy.deepcopy(next(x for x in json.loads((KB / "sources.json").read_text()) if x["acquisition"]["status"] == "to_obtain"))
    s["acquisition"].update(status="obtained", url=None, url_confirmed=False, url_checked_on=None)
    assert errors("source.schema.json", s)
    s["acquisition"].update(url="https://www.rbi.org.in/x.pdf", url_confirmed=True, url_checked_on="2026-12-30", file="rbi-cb-kyc-2025.pdf",
                            sha256="0" * 64, retrieved_on="2026-12-30", retrieved_by="A Person")
    assert errors("source.schema.json", s) == []
    s["acquisition"]["url_checked_on"] = None   # a confirmed URL needs the date it was checked
    assert errors("source.schema.json", s)
    s["acquisition"]["url_checked_on"] = "2026-12-30"
    assert errors("source.schema.json", s) == []


def test_acquisition_manifest_is_up_to_date():
    sys.path.insert(0, str(KB / "tools"))
    import manifest
    assert (KB / "ACQUISITION.md").read_text() == manifest.render(*(json.loads((KB / f).read_text()) for f in ("sources.json", "proposed_sources.json")))


def test_proposed_sources_are_pending_review_and_never_collected():
    sources = {s["id"] for s in json.loads((KB / "sources.json").read_text())}
    for s in json.loads((KB / "proposed_sources.json").read_text()):
        assert errors("source.schema.json", s) == [], s["id"]
        assert s["review_status"] == "PENDING_REVIEW" and s["origin"] is None and s["id"] not in sources
        assert s["acquisition"]["status"] == "to_obtain" and s["acquisition"]["file"] is None
        assert s["verification"]["status"] == "DRAFT"


def test_register_titles_are_kept_and_corrections_recorded_separately():
    sources = json.loads((KB / "sources.json").read_text())
    for s in sources:
        if s["origin"]["row"]:
            assert s["title"] == s["origin"]["title"], s["id"]   # the team's title, unchanged
    nsfe = next(s for s in sources if s["origin"]["row"] == 5)
    assert nsfe["title"] == "Financial Literacy / FEPA report" and nsfe["validation"]["currency"] == "outdated"
    assert {c["field"] for c in nsfe["corrections"]} == {"title", "currency"}
    beaware = next(s for s in sources if s["origin"]["row"] == 2)
    assert beaware["publication_date"] is None and beaware["edition"] is None and beaware["validation"]["currency"] == "unknown"


def test_every_stored_fact_and_passage_matches_its_schema():
    for p in (KB / "facts").glob("*.json"):
        for f in json.loads(p.read_text()):
            assert errors("fact.schema.json", f) == [], f["id"]
    for p in (KB / "passages").glob("*/*.md"):
        _, head, body = p.read_text().split("---\n", 2)
        assert errors("passage.schema.json", json.loads(head)) == [], p.name
        assert body.strip()
