"""Collectors. Each returns (events, baseline, raw). Only code writes facts; no LLM here."""
import html
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import timedelta

from .http import FetchError, get

MAX_TEXT = 15000
TIER = {"SEC": "1차 원문", "ClinicalTrials": "공식 DB", "PubMed": "1차 원문", "EarningsCalendar": "발견용"}


def event(source, etype, ident, c_ticker, title, date, url, query, facts, now,
          text="", item_code="", changes=None, snapshot=None):
    return {
        "event_id": f"{source}:{ident}", "ticker": c_ticker, "source": source,
        "source_tier": TIER[source], "event_type": etype, "identifier": ident,
        "item_code": item_code, "title": title, "date": date, "url": url,
        "search_query": query, "collected_at": now, "facts": facts,
        "changes": changes or [], "source_text": text[:MAX_TEXT], "snapshot": snapshot,
    }


def html_to_text(s):
    s = re.sub(r"(?is)<(script|style|ix:header)\b.*?</\1>", " ", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip()


# ---------- SEC EDGAR ----------
def sec(c, since, seen, now):
    ua = os.environ.get("SEC_USER_AGENT")
    if not ua:
        raise FetchError("SEC_USER_AGENT 미설정")
    h = {"User-Agent": ua}
    d = get(f"https://data.sec.gov/submissions/CIK{c['cik']}.json", headers=h).json()
    r = d["filings"]["recent"]
    rows = [dict(zip(r, vals)) for vals in zip(*r.values())]
    # shortcut: only filings.recent (~last 1000 filings) is read; enough for a 30-day window
    rows = [x for x in rows if x["form"] in ("8-K", "8-K/A") and x["filingDate"] >= since.isoformat()]
    events = []
    for x in rows:
        acc = x["accessionNumber"]
        if f"SEC:{acc}" in seen:
            continue
        base = f"https://www.sec.gov/Archives/edgar/data/{int(c['cik'])}/{acc.replace('-', '')}"
        url = f"{base}/{x['primaryDocument']}"
        try:
            text = sec_text(base, x["primaryDocument"], h)
        except FetchError as e:
            text = f"[원문 텍스트 확인 불가: {e}]"
        events.append(event(
            "SEC", x["form"], acc, c["ticker"],
            f"[{x['form']}] Item {x['items'] or '-'} — {c['name']}", x["filingDate"], url,
            f"CIK {c['cik']} form 8-K", x, now, text=text, item_code=x["items"]))
    return events, {}, rows


def sec_text(base, primary, h):
    time.sleep(0.15)  # SEC limit: 10 req/s
    names = [i["name"] for i in get(f"{base}/index.json", headers=h).json()["directory"]["item"]]
    # shortcut: exhibits found by file name (ex99*), not by the filing's exhibit table
    docs = [primary] + [n for n in names if re.search(r"ex-?99", n, re.I) and n.lower().endswith((".htm", ".html", ".txt"))]
    parts = []
    for n in dict.fromkeys(docs):
        time.sleep(0.15)
        parts.append(f"[{n}] " + html_to_text(get(f"{base}/{n}", headers=h).text))
    return "\n".join(parts)


# ---------- ClinicalTrials.gov v2 ----------
CT_URL = "https://clinicaltrials.gov/api/v2/studies"
CT_FIELDS = ("NCTId,BriefTitle,LeadSponsorName,OverallStatus,Phase,Condition,InterventionName,"
             "PrimaryCompletionDate,EnrollmentCount,HasResults,LastUpdatePostDate,StudyFirstPostDate,BriefSummary")
TRACKED = ("status", "phase", "primary_completion", "enrollment", "has_results")


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s.lower()).split())


def is_lead(lead, aliases):
    return any(norm(a) in norm(lead) for a in aliases)


def ctgov(c, since, seen, snap, now):
    studies, raw = {}, []
    for spons in c["ctgov_sponsors"]:
        token = None
        while True:
            p = {"query.spons": spons, "pageSize": 100, "fields": CT_FIELDS}
            if token:
                p["pageToken"] = token
            d = get(CT_URL, params=p).json()
            raw.append(d)
            for s in d.get("studies", []):
                studies[s["protocolSection"]["identificationModule"]["nctId"]] = s
            token = d.get("nextPageToken")
            if not token:
                break
            time.sleep(1.3)  # CT.gov ~50 req/min (unverified); LLY needs ~30 pages
    events, baseline = [], {}
    for nct, s in studies.items():
        p = s["protocolSection"]
        lead = p["sponsorCollaboratorsModule"]["leadSponsor"]["name"]
        if not is_lead(lead, c["lead_sponsor_aliases"]):
            continue  # collaborator-only trials excluded (G1)
        st, des = p["statusModule"], p.get("designModule", {})
        cur = {
            "status": st.get("overallStatus"),
            "phase": ",".join(des.get("phases", [])),
            "primary_completion": st.get("primaryCompletionDateStruct", {}).get("date"),
            "enrollment": des.get("enrollmentInfo", {}).get("count"),
            "has_results": s.get("hasResults", False),
        }
        upd = st["lastUpdatePostDateStruct"]["date"]
        key = f"ClinicalTrials:{nct}"
        old = snap.get(key)
        first = st.get("studyFirstPostDateStruct", {}).get("date", "")
        if old is None:
            if first < since.isoformat():
                baseline[key] = cur  # existing trial not yet tracked: remember silently, report only later changes
                continue
            etype, changes = "trial_new", []
            title = f"[{nct}] 신규 추적: {p['identificationModule'].get('briefTitle', '')}"
        else:
            changes = [{"field": k, "old": old.get(k), "new": cur[k]} for k in TRACKED if old.get(k) != cur[k]]
            if not changes:
                continue  # lastUpdate-only edits are minor (G2)
            etype = "trial_changed"
            title = f"[{nct}] " + "; ".join(f"{x['field']}: {x['old']}→{x['new']}" for x in changes)
        ident = f"{nct}@{upd}"
        if f"ClinicalTrials:{ident}" in seen:
            continue
        facts = dict(cur, lead_sponsor=lead, last_update=upd, first_posted=first,
                     conditions=p.get("conditionsModule", {}).get("conditions", []),
                     interventions=[i["name"] for i in p.get("armsInterventionsModule", {}).get("interventions", [])],
                     brief_title=p["identificationModule"].get("briefTitle"))
        events.append(event(
            "ClinicalTrials", etype, ident, c["ticker"], title, upd,
            f"https://clinicaltrials.gov/study/{nct}", f"query.spons={','.join(c['ctgov_sponsors'])}",
            facts, now, text=p.get("descriptionModule", {}).get("briefSummary", ""),
            changes=changes, snapshot=[key, cur]))
    return events, baseline, raw


# ---------- PubMed ----------
EU = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def pubmed(c, since, seen, now):
    base = {"db": "pubmed", "tool": "biowatch"}
    if os.environ.get("NCBI_API_KEY"):
        base["api_key"] = os.environ["NCBI_API_KEY"]
    q = c["pubmed_query"]
    # shortcut: retmax 200 per run; raise if a company ever exceeds it in one window
    d = get(f"{EU}/esearch.fcgi", params=dict(base, term=q, datetype="edat", mindate=since.strftime("%Y/%m/%d"),
                                               maxdate="3000", retmode="json", retmax=200)).json()
    ids = [i for i in d["esearchresult"]["idlist"] if f"PubMed:{i}" not in seen]
    if not ids:
        return [], {}, d
    time.sleep(0.4)  # NCBI limit: 3 req/s without key
    xml = get(f"{EU}/efetch.fcgi", params=dict(base, id=",".join(ids), retmode="xml")).text
    events = []
    for a in ET.fromstring(xml).findall("PubmedArticle"):
        m = a.find("MedlineCitation")
        art = m.find("Article")
        pmid = m.findtext("PMID")
        title = "".join(art.find("ArticleTitle").itertext())
        doi = next((e.text for e in a.findall("PubmedData/ArticleIdList/ArticleId") if e.get("IdType") == "doi"), None)
        ed = a.find("PubmedData/History/PubMedPubDate[@PubStatus='entrez']")
        date = f"{ed.findtext('Year')}-{int(ed.findtext('Month')):02d}-{int(ed.findtext('Day')):02d}" if ed is not None else None
        abstract = " ".join("".join(t.itertext()) for t in art.findall("Abstract/AbstractText"))
        facts = {"pmid": pmid, "doi": doi, "journal": art.find("Journal").findtext("Title"),
                 "entrez_date": date, "article_title": title}
        events.append(event("PubMed", "paper", pmid, c["ticker"], title, date,
                            f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", q, facts, now, text=abstract))
    return events, {}, {"esearch": d, "efetch_ids": ids}


# ---------- FMP earnings calendar ----------
def fmp(companies, today, days_ahead, seen, snap, now):
    key = os.environ.get("FMP_API_KEY")
    if not key:
        raise FetchError("FMP_API_KEY 미설정")
    end = today + timedelta(days=days_ahead)
    d = get("https://financialmodelingprep.com/stable/earnings-calendar",
            params={"from": today.isoformat(), "to": end.isoformat(), "apikey": key}).json()
    if not isinstance(d, list):
        raise FetchError(f"FMP 응답 형식 오류: {str(d)[:200]}")
    events = []
    for c in companies:
        rows = sorted((r for r in d if r.get("symbol") == c["ticker"]), key=lambda r: r["date"])
        if not rows:
            continue
        r = rows[0]
        ident = f"{c['ticker']} {r['date']}"
        if f"EarningsCalendar:{ident}" in seen:
            continue
        skey = f"EarningsCalendar:{c['ticker']}"
        old = snap.get(skey)
        moved = old is not None and old >= today.isoformat() and old != r["date"]
        etype = "earnings_moved" if moved else "earnings_scheduled"
        title = f"[실적일] {c['ticker']} {old}→{r['date']}" if moved else f"[실적일] {c['ticker']} {r['date']}"
        events.append(event("EarningsCalendar", etype, ident, c["ticker"], title, r["date"],
                             "https://financialmodelingprep.com/stable/earnings-calendar",  # 원 출처 API (키 제외)
                             f"symbol={c['ticker']}", r, now,
                             changes=[{"field": "date", "old": old, "new": r["date"]}] if moved else [],
                             snapshot=[skey, r["date"]]))
    # total_rows: lets us tell "FMP returned nothing" (plan/limit) from "no earnings for our tickers"
    return events, {}, {"total_rows": len(d), "matched": [r for r in d if r.get("symbol") in {c["ticker"] for c in companies}]}

