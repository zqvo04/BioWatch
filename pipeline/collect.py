"""Stage 1: collect -> diff -> data/runs/<run_id>/events.json. No LLM."""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import sources

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "state" / "state.json"


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"seen": {}, "snapshot": {}}


def save_state(st):
    STATE.parent.mkdir(exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    tmp.replace(STATE)  # atomic


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1))


def collect(today=None, config=ROOT / "config" / "watchlist.yaml"):
    cfg = yaml.safe_load(Path(config).read_text())
    active = [c for c in cfg["companies"] if c.get("active")]
    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat(timespec="seconds")
    today = today or date.today()
    since = today - timedelta(days=cfg["lookback_days"])
    pending = ROOT / "data" / "pending"
    if (pending / "events.json").exists():
        raise RuntimeError("data/pending/events.json 미처리 상태 — publish 먼저 실행 필요")
    st = load_state()
    seen, snap = st["seen"], st["snapshot"]
    run_id = now_dt.strftime("%Y-%m-%dT%H%M%SZ")
    raw_dir = ROOT / "data" / "raw" / today.isoformat()
    events, baseline, status = [], {}, {}

    def attempt(name, fn):
        try:
            evs, base, raw = fn()
        except Exception as e:  # one source failing must not stop the others
            status[name] = f"확인 불가: {type(e).__name__}: {e}"
            return
        events.extend(evs)
        baseline.update(base)
        write_json(raw_dir / f"{name.replace(':', '_')}_{now_dt:%H%M%S}.json", raw)  # kept as Actions artifact (90d), not in git
        status[name] = f"ok ({len(evs)}건)"

    for c in active:
        t = c["ticker"]
        attempt(f"SEC:{t}", lambda: sources.sec(c, since, seen, now))
        attempt(f"ClinicalTrials:{t}", lambda: sources.ctgov(c, since, seen, snap, now))
        attempt(f"PubMed:{t}", lambda: sources.pubmed(c, since, seen, now))
    attempt("EarningsCalendar", lambda: sources.fmp(active, today, cfg["fmp_days_ahead"], seen, snap, now))

    (pending / "classified.json").unlink(missing_ok=True)  # stale LLM output from a late upload
    if events or baseline:  # baseline alone still needs publish to store it
        write_json(pending / "events.json", {"run_id": run_id, "collected_at": now, "since": since.isoformat(),
                                             "source_status": status, "events": events})
        if baseline:  # separate file: Hermes reads only events.json (LLM context + its local logs stay small)
            write_json(pending / "baseline.json", baseline)
    return status
