"""Stage 3: validate classified.json -> write Notion Events DB -> update state -> print summary."""
import json
import os
import shutil

import requests

from . import collect as C
from .collect import load_state, save_state, write_json
from .validate import validate

NOTION = "https://api.notion.com/v1"


def _t(s):
    s = "" if s is None else str(s)
    return [{"text": {"content": s[:2000]}}] if s else []


def properties(e, c):
    p = {
        "Title": {"title": _t(e["title"])},
        "Ticker": {"select": {"name": e["ticker"]}},
        "Source": {"select": {"name": e["source"]}},
        "Source Tier": {"select": {"name": e["source_tier"]}},
        "Status": {"select": {"name": "미확인"}},
        "Date": {"date": {"start": e["date"]} if e["date"] else None},
        "Identifier": {"rich_text": _t(e["identifier"])},
        "Item Code": {"rich_text": _t(e["item_code"])},
        "Search Query": {"rich_text": _t(e["search_query"])},
        "URL": {"url": e["url"]},
        "Collected At": {"date": {"start": e["collected_at"]}},
        "Event Type": {"select": {"name": e["event_type"]}},
    }
    if c:
        p["Priority"] = {"select": {"name": c["priority"]}}
        p["Why Relevant"] = {"rich_text": _t(c["why_relevant"])}
        p["Article Candidate"] = {"checkbox": c["article_candidate"]}
        p["Classification"] = {"select": {"name": "LLM완료"}}
    else:
        p["Why Relevant"] = {"rich_text": _t("미분류")}
        p["Article Candidate"] = {"checkbox": False}
        p["Classification"] = {"select": {"name": "미분류"}}
    return p


def body(e):
    info = json.dumps({"collected_at": e["collected_at"], "facts": e["facts"], "changes": e["changes"]},
                      ensure_ascii=False, indent=1)
    return [{"object": "block", "type": "code",
             "code": {"language": "json", "rich_text": _t(info[:1990])}}]


class Notion:
    def __init__(self):
        self.db = os.environ["NOTION_EVENTS_DB"]
        self.h = {"Authorization": f"Bearer {os.environ['NOTION_TOKEN']}",
                  "Notion-Version": "2022-06-28", "Content-Type": "application/json"}

    def _post(self, path, payload):
        r = requests.post(f"{NOTION}{path}", headers=self.h, json=payload, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"Notion {path} HTTP {r.status_code}: {r.text[:300]}")
        return r.json()

    def exists(self, ident):
        q = {"filter": {"property": "Identifier", "rich_text": {"equals": ident}}, "page_size": 1}
        return bool(self._post(f"/databases/{self.db}/query", q)["results"])

    def create(self, e, props):
        self._post("/pages", {"parent": {"database_id": self.db}, "properties": props, "children": body(e)})


def load_classified(run_dir):
    """None = LLM failed (missing/unparseable/not a list) -> all events 미분류."""
    try:
        cls = json.loads((run_dir / "classified.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return cls if isinstance(cls, list) else None


def archive(run_dir, run_id):
    """Move processed data/pending -> data/runs/<run_id> so the next collect can start."""
    shutil.move(str(run_dir), str(C.ROOT / "data" / "runs" / run_id))


def publish(run_dir=None, dry_run=False, wait_llm=False):
    """wait_llm: if events exist but classified.json is not there yet, do nothing (Hermes still working)."""
    run_dir = run_dir or C.ROOT / "data" / "pending"
    if not (run_dir / "events.json").exists():
        print("처리할 pending 없음")
        return 0
    run = json.loads((run_dir / "events.json").read_text())
    events = run["events"]
    if wait_llm and events and not (run_dir / "classified.json").exists():
        print(f"LLM 분류 대기 중 ({len(events)}건)")
        return 0
    cls = load_classified(run_dir) if events else []
    failed = {k: v for k, v in run["source_status"].items() if not v.startswith("ok")}
    if cls is not None and events:
        errs = validate(events, cls)
        if errs:
            msg = "🚨 BioWatch 검증 실패 — Notion 쓰기 전체 중단\n" + "\n".join(f"- {x}" for x in errs)
            (run_dir / "summary.md").write_text(msg)
            print(msg)
            if not dry_run:
                archive(run_dir, run["run_id"] + "-validation-failed")  # events stay unseen -> re-collected next run
            return 1
    by_id = {x["event_id"]: x for x in cls or []}

    st = load_state()
    notion = None if dry_run else Notion()
    payload, written, skipped = [], [], 0
    for e in events:
        props = properties(e, by_id.get(e["event_id"]))
        if dry_run:
            payload.append({"event_id": e["event_id"], "properties": props, "children": body(e)})
            written.append(e)
            continue
        if notion.exists(e["identifier"]):
            skipped += 1
        else:
            notion.create(e, props)
            written.append(e)
        st["seen"][e["event_id"]] = e["collected_at"]
        if e["snapshot"]:
            st["snapshot"][e["snapshot"][0]] = e["snapshot"][1]
        save_state(st)  # after each write, so a crash never re-writes finished events
    if dry_run:
        write_json(run_dir / "notion_payload.json", payload)
    else:
        st["snapshot"].update(run.get("baseline", {}))  # pre-split pending files kept baseline inline
        if (run_dir / "baseline.json").exists():
            st["snapshot"].update(json.loads((run_dir / "baseline.json").read_text()))
        save_state(st)

    if not written and not failed:
        if not dry_run:
            archive(run_dir, run["run_id"])
        return 0  # nothing new: no notification
    lines = [f"📡 BioWatch {run['run_id']}{' (dry-run)' if dry_run else ''}: 신규 {len(written)}건"
             + (f", Notion 중복 {skipped}건 건너뜀" if skipped else "")
             + (" — LLM 결과 없음, 전부 미분류" if events and cls is None else "")]
    for e in written:
        c = by_id.get(e["event_id"])
        lines.append(f"- [{c['priority'] if c else '미분류'}] {e['ticker']} {e['title'][:90]}")
    for k, v in failed.items():
        lines.append(f"⚠️ {k}: {v}")
    msg = "\n".join(lines)
    (run_dir / "summary.md").write_text(msg)
    print(msg)
    if not dry_run:
        archive(run_dir, run["run_id"])
    return 0
