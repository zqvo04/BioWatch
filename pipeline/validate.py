"""Checks LLM output: every number/ID it mentions must exist in the collected source for that event."""
import json
import re

PRIORITIES = {"High", "Med", "Low"}
IDS = re.compile(r"NCT\d{8}|\d{10}-\d{2}-\d{6}|10\.\d{4,9}/[^\s,;)\]]+", re.I)
NUM = re.compile(r"\d+(?:[.,]\d+)*")


def haystack(e):
    return " ".join([e["title"], e["identifier"], e["date"] or "", e["source_text"],
                     json.dumps(e["facts"], ensure_ascii=False), json.dumps(e["changes"], ensure_ascii=False)])


def validate(events, cls):
    """Returns a list of error strings; empty list = pass."""
    by_id = {e["event_id"]: e for e in events}
    errs = []
    items = [x for x in cls if isinstance(x, dict)]
    ids = [x.get("event_id") for x in items]
    if len(items) != len(cls) or sorted(map(str, ids)) != sorted(by_id):
        errs.append(f"event_id 집합 불일치: 입력 {len(by_id)}건 / 출력 {len(cls)}건")
    for x in items:
        e = by_id.get(x.get("event_id"))
        if e is None:
            continue
        eid = e["event_id"]
        if x.get("priority") not in PRIORITIES:
            errs.append(f"{eid}: priority 값 오류 {x.get('priority')!r}")
        if not isinstance(x.get("article_candidate"), bool):
            errs.append(f"{eid}: article_candidate 가 bool 아님")
        w = x.get("why_relevant")
        if not isinstance(w, str) or not w.strip():
            errs.append(f"{eid}: why_relevant 비어 있음")
            continue
        hay = haystack(e)
        flat = hay.replace(",", "")
        for tok in IDS.findall(w) + NUM.findall(w):
            if tok not in hay and tok.replace(",", "") not in flat:
                errs.append(f"{eid}: 원본에 없는 값 {tok!r}")
    return errs
