import json
from datetime import date
from pathlib import Path

import pytest
import requests

from pipeline import collect as C
from pipeline import http, publish as P, sources
from pipeline.validate import validate

FX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 10)
CFG = """
lookback_days: 30
fmp_days_ahead: 90
companies:
  - {ticker: ABCL, active: true, name: AbCellera Biologics Inc., cik: "0001703057",
     ctgov_sponsors: [AbCellera], lead_sponsor_aliases: [abcellera], pubmed_query: '"AbCellera"[ad]'}
"""


class Resp:
    def __init__(self, data=None, text=""):
        self.data, self.text = data, text

    def json(self):
        return self.data


def fake_get(url, params=None, headers=None):
    if "submissions" in url:
        return Resp(json.loads((FX / "sec_submissions.json").read_text()))
    if url.endswith("index.json"):
        return Resp({"directory": {"item": [{"name": "abcl-20261201.htm"}, {"name": "ex99-1.htm"}]}})
    if "sec.gov/Archives" in url:
        return Resp(text="<html><ix:header>junk</ix:header><p>Revenue was $12.5 million</p></html>")
    if "clinicaltrials" in url:
        return Resp(json.loads((FX / "ctgov_abcellera.json").read_text()))
    if "esearch" in url:
        return Resp({"esearchresult": {"idlist": ["41927576", "40622281"]}})
    if "efetch" in url:
        return Resp(text=(FX / "pubmed_efetch.xml").read_text())
    if "financialmodelingprep" in url:
        return Resp([{"symbol": "ABCL", "date": "2027-02-20", "epsEstimated": -0.3},
                     {"symbol": "XYZ", "date": "2027-01-05"}])
    raise AssertionError(url)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "ROOT", tmp_path)
    monkeypatch.setattr(C, "STATE", tmp_path / "state" / "state.json")
    monkeypatch.setattr(sources, "get", fake_get)
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    monkeypatch.setenv("SEC_USER_AGENT", "test test@example.com")
    monkeypatch.setenv("FMP_API_KEY", "k")
    (tmp_path / "cfg.yaml").write_text(CFG)
    return tmp_path


def run(env):
    C.collect(TODAY, env / "cfg.yaml")
    d = env / "data" / "pending"
    r = json.loads((d / "events.json").read_text())
    b = d / "baseline.json"
    r["baseline"] = json.loads(b.read_text()) if b.exists() else {}
    assert "baseline" not in json.loads((d / "events.json").read_text())  # Hermes never sees baseline
    (d / "events.json").rename(d / "events.done.json")
    b.unlink(missing_ok=True)  # let the next collect start (publish normally archives)
    return d, r


def test_collect_all_sources(env):
    _, r = run(env)
    ids = {e["event_id"] for e in r["events"]}
    assert "SEC:0001703057-26-000101" in ids  # 8-K in window
    assert "SEC:0001703057-25-000050" not in ids  # outside lookback
    assert not any("000099" in i for i in ids)  # 10-Q ignored
    assert "PubMed:41927576" in ids
    assert "EarningsCalendar:ABCL 2027-02-20" in ids
    sec = next(e for e in r["events"] if e["source"] == "SEC")
    assert "12.5 million" in sec["source_text"] and "junk" not in sec["source_text"]
    assert all(v.startswith("ok") for v in r["source_status"].values())


def test_ctgov_excludes_collaborator_only_trials(env):
    _, r = run(env)
    assert not [e for e in r["events"] if e["source"] == "ClinicalTrials"]  # first posted 2025 -> baseline only
    assert "ClinicalTrials:NCT07108894" in r["baseline"]
    assert "ClinicalTrials:NCT04701658" not in r["baseline"]  # Lilly-led: excluded entirely


def test_ctgov_newly_posted_trial_is_event(env, monkeypatch):
    data = json.loads((FX / "ctgov_abcellera.json").read_text())
    for s in data["studies"]:
        s["protocolSection"]["statusModule"]["studyFirstPostDateStruct"]["date"] = "2026-12-01"
    monkeypatch.setattr(sources, "get", lambda url, **kw: Resp(data) if "clinicaltrials" in url else fake_get(url, **kw))
    _, r = run(env)
    ct = [e for e in r["events"] if e["source"] == "ClinicalTrials"]
    assert [(e["identifier"], e["event_type"]) for e in ct] == [("NCT07108894@2026-12-08", "trial_new")]


def test_dedup_second_run_writes_nothing(env):
    d, r = run(env)
    assert len(r["events"]) == 4  # SEC 1, PubMed 2, FMP 1 (CT trial baselined)
    st = C.load_state()  # simulate a successful publish
    for e in r["events"]:
        st["seen"][e["event_id"]] = "x"
        if e["snapshot"]:
            st["snapshot"][e["snapshot"][0]] = e["snapshot"][1]
    st["snapshot"].update(r["baseline"])
    C.save_state(st)
    C.collect(TODAY, env / "cfg.yaml")
    assert not (env / "data" / "pending" / "events.json").exists()  # nothing new -> no pending at all


def test_ctgov_change_detected(env):
    st = C.load_state()
    st["snapshot"]["ClinicalTrials:NCT07108894"] = {
        "status": "RECRUITING", "phase": "PHASE1", "primary_completion": None, "enrollment": None, "has_results": False}
    C.save_state(st)
    _, r = run(env)
    ct = next(e for e in r["events"] if e["source"] == "ClinicalTrials")
    assert ct["event_type"] == "trial_changed"
    assert {"field": "status", "old": "RECRUITING", "new": "ACTIVE_NOT_RECRUITING"} in ct["changes"]


def test_source_failure_is_isolated(env, monkeypatch):
    def broken(url, **kw):
        if "clinicaltrials" in url:
            raise http.FetchError("timeout")
        return fake_get(url, **kw)
    monkeypatch.setattr(sources, "get", broken)
    _, r = run(env)
    assert r["source_status"]["ClinicalTrials:ABCL"].startswith("확인 불가")
    assert any(e["source"] == "PubMed" for e in r["events"])


def test_empty_results(env, monkeypatch):
    def empty(url, **kw):
        if "esearch" in url:
            return Resp({"esearchresult": {"idlist": []}})
        if "clinicaltrials" in url:
            return Resp({"studies": []})
        return fake_get(url, **kw)
    monkeypatch.setattr(sources, "get", empty)
    _, r = run(env)
    assert r["source_status"]["PubMed:ABCL"] == "ok (0건)"


def test_missing_keys_reported(env, monkeypatch):
    monkeypatch.delenv("SEC_USER_AGENT")
    _, r = run(env)
    assert "SEC_USER_AGENT 미설정" in r["source_status"]["SEC:ABCL"]


def test_http_retries_429_then_succeeds(monkeypatch):
    class R:
        def __init__(self, code):
            self.status_code = code
    seq = iter([R(429), R(200)])
    monkeypatch.setattr(http.requests, "get", lambda *a, **k: next(seq))
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    assert http.get("https://x").status_code == 200


def test_http_gives_up_and_hides_params(monkeypatch):
    def boom(*a, **k):
        raise requests.Timeout()
    monkeypatch.setattr(http.requests, "get", boom)
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    with pytest.raises(http.FetchError) as ei:
        http.get("https://x", params={"apikey": "SECRET"})
    assert "SECRET" not in str(ei.value)


# ---------- validator / publish ----------
def ev():
    return {"event_id": "ClinicalTrials:NCT07108894@2026-12-08", "title": "[NCT07108894] 신규 추적",
            "identifier": "NCT07108894@2026-12-08", "date": "2026-12-08",
            "source_text": "Phase 1 study enrolling 48 participants", "facts": {"phase": "PHASE1"}, "changes": []}


def cls(w, **kw):
    return [dict({"event_id": ev()["event_id"], "priority": "Med", "article_candidate": False, "why_relevant": w}, **kw)]


def test_validator_passes_grounded_output():
    assert validate([ev()], cls("NCT07108894 시험이 48명 규모 1상으로 추적 시작.")) == []


def test_validator_blocks_invented_number_and_id():
    errs = validate([ev()], cls("NCT09999999 에서 ORR 62% 보고."))
    assert any("NCT09999999" in e for e in errs) and any("62" in e for e in errs)


def test_validator_blocks_bad_shape():
    assert validate([ev()], [])  # missing event
    assert validate([ev()], cls("ok", priority="Urgent"))


def _publish_env(env):
    e = dict(ev(), ticker="ABCL", source="ClinicalTrials", source_tier="공식 DB", event_type="trial_new",
             item_code="", url="https://clinicaltrials.gov/study/NCT07108894", search_query="q",
             collected_at="2026-12-10T00:00:00+00:00", snapshot=None)
    d = env / "data" / "runs" / "r1"
    C.write_json(d / "events.json", {"run_id": "r1", "source_status": {"SEC:ABCL": "ok (0건)"}, "events": [e]})
    return d


def test_publish_without_llm_marks_unclassified(env):
    d = _publish_env(env)
    assert P.publish(d, dry_run=True) == 0
    props = json.loads((d / "notion_payload.json").read_text())[0]["properties"]
    assert props["Classification"]["select"]["name"] == "미분류"
    assert "Priority" not in props


def test_publish_stops_on_validation_failure(env):
    d = _publish_env(env)
    (d / "classified.json").write_text(json.dumps(cls("ORR 62% 달성")))
    assert P.publish(d, dry_run=True) == 1
    assert not (d / "notion_payload.json").exists()


class FakeNotion:
    rows = []

    def exists(self, ident):
        return ident in self.rows

    def create(self, e, props):
        self.rows.append(e["identifier"])


def _pending(env):
    d = _publish_env(env)
    p = env / "data" / "pending"
    d.rename(p)
    return p


def test_publish_waits_for_llm_then_archives(env, monkeypatch):
    monkeypatch.setattr(P, "Notion", FakeNotion)
    FakeNotion.rows = []
    p = _pending(env)
    assert P.publish(wait_llm=True) == 0 and (p / "events.json").exists()  # Hermes not done: untouched
    (p / "classified.json").write_text(json.dumps(cls("NCT07108894 1상 신규 추적.")))
    assert P.publish(wait_llm=True) == 0
    assert not p.exists() and (env / "data" / "runs" / "r1" / "summary.md").exists()
    assert FakeNotion.rows == ["NCT07108894@2026-12-08"]
    assert "ClinicalTrials:NCT07108894@2026-12-08" in C.load_state()["seen"]
    assert P.publish() == 0  # nothing pending anymore


def test_publish_fallback_without_llm_writes_unclassified(env, monkeypatch):
    monkeypatch.setattr(P, "Notion", FakeNotion)
    FakeNotion.rows = []
    _pending(env)
    assert P.publish() == 0 and FakeNotion.rows == ["NCT07108894@2026-12-08"]


def test_validation_failure_archives_and_keeps_unseen(env, monkeypatch):
    monkeypatch.setattr(P, "Notion", FakeNotion)
    FakeNotion.rows = []
    p = _pending(env)
    (p / "classified.json").write_text(json.dumps(cls("ORR 62%")))
    assert P.publish() == 1
    assert FakeNotion.rows == [] and not p.exists()
    assert (env / "data" / "runs" / "r1-validation-failed").exists()
    assert C.load_state()["seen"] == {}


def test_collect_refuses_when_previous_pending_unprocessed(env):
    _pending(env)
    with pytest.raises(RuntimeError):
        C.collect(TODAY, env / "cfg.yaml")
