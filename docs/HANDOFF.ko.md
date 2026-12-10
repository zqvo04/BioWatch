# BioWatch 이벤트 파이프라인 — 중단 시점 인수인계 (2026-12-10)

**상태: 중단 (최종 결정, 2026-12-10).**
**사유:**
1. Hermes Agent 의 LLM 공급자 한도 때문에 여러 루틴 작업을 함께 돌리기 어려움 → LLM 분류 단계 미구현.
2. **수집 기준이 애매함** — 무엇을 "알릴 가치가 있는 새 이벤트"로 볼지 기준이 확정되지 않음 (10장).

**마지막 지점:** 수집은 실데이터로 동작 확인, LLM 단계 없음, Notion 실제 쓰기 0회, 워크플로 2개 비활성화.
검토했던 대안 "C. LLM 없이 `미분류`로만 운영" 도 실행하지 않고 중단함. Hermes 토큰 발급·예약 등록도 하지 않음.

---

## 1. 한눈에 보기

| 구성 | 상태 |
|---|---|
| 수집 코드 (SEC·CT.gov·FMP·PubMed, 6개 기업) | ✅ 완성, GitHub Actions 실데이터 실행 성공 (2026-12-10) |
| 검증기 (LLM 출력 숫자·ID ↔ 원본 대조) | ✅ 완성, 테스트 통과. Notion 실제 경로는 미실행 |
| Notion 기록 (publish) | ⚠️ 코드 완성, **실제 Notion 쓰기는 한 번도 실행 안 됨** |
| LLM 분류 (Hermes) | ❌ 미등록 (프로젝트 중단 사유) |
| GitHub Actions 비밀값 | ✅ `SEC_USER_AGENT`, `FMP_API_KEY`, `NOTION_TOKEN` 등록됨 |
| Notion Events DB 필드 추가 | ✅ `Collected At`, `Event Type`, `Classification` 추가, URL 설명 변경 |
| 테스트 | ✅ 19개 통과 (`python -m pytest -q`) |

## 2. 구조 (최종 설계)

```
월·수·금 UTC 13:00  Actions collect   수집 → data/pending/events.json (+ baseline.json) 커밋
         UTC 14:00  Hermes (미등록)   events.json 읽기 → 분류 → data/pending/classified.json 업로드
         업로드 즉시 Actions publish   검증 → Notion 기록 → data/runs/<id>/ 로 보관, state 커밋
         UTC 18:00  Actions publish   (예비) LLM 결과 없으면 '미분류'로 Notion 기록
```

- 로컬 PC 설치 없음 (사용자 요구: 로컬 디스크에 파일 남기지 않기).
- 사실(날짜·수치·ID)은 코드만 기록. LLM 은 Priority / Article Candidate / Why Relevant 만.
- 검증 실패 1건이라도 → Notion 쓰기 전체 중단 + 워크플로 실패(GitHub 메일). 이벤트는 미기록 상태로 남아 다음 수집 때 재후보.
- LLM 실패(파일 없음·형식 깨짐) → 전부 `미분류` 로 기록.
- 중복 방지: `state/state.json` 의 `seen`(event_id) + Notion `Identifier` 조회 2중.

## 3. 예약 실행: 비활성화됨 (2026-12-10)

collect, publish 두 워크플로 모두 `disabled_manually` (GitHub Actions 에서 수동 비활성화, API 로 확인).
- Notion 에는 아무것도 기록되지 않았다 (Events DB 0행).
- `data/pending/` 에 21건이 분류 대기 상태로 남아 있다 (2026-12-10 수집분).

재개: Actions → collect / publish 각각 → `···` → **Enable workflow**.
Enable 하는 순간부터 예약(UTC 13:00 수집, 18:00 예비 publish)이 다시 돈다. LLM 단계를 정하기 전에 켜면 publish 예비 실행이 대기 21건을 `미분류`로 기록한다.

## 4. 결정 기록 (승인 게이트)

| 게이트 | 결정 |
|---|---|
| G1 | 2026-07 파이프라인 코드 없음 → 기존 `zqvo04/BioWatch` 에 신규 구현. (`stock-watch` 는 기술적 분석 도구라 재사용 안 함) 수집 범위: SEC 8-K/8-K/A, CT.gov 리드 스폰서 시험, FMP 90일 실적일, PubMed `[ad]` 소속기관 검색 |
| G2 | events.json 스키마, diff 규칙, Notion 매핑(기존 필드 + 추가 3개), 중요도 기준, 프롬프트(`prompts/classify.md`). 검증 실패 시 전체 중단 |
| G3 | ABCL 단독 구현·실데이터 테스트 |
| G4 | 6개 기업 확장. CRSP 는 Vertex 주관 공동개발 시험 포함 |
| G5 (부분) | Notion 필드 추가, main 반영. 실행 방식은 로컬 Hermes → **GitHub Actions(수집·기록) + Hermes(LLM만)** 로 재설계 |

## 5. 실데이터로 확인된 것

- 2026-12-10 Actions collect: 19개 출처 모두 `ok`. **SEC 는 GitHub Actions IP 에서 정상** (이메일 포함 User-Agent 필요, 없으면 403).
- 결과: LLY 8-K 1, LLY 시험 10, LLY 논문 6, SDGR 논문 3, HIMS 시험 1 = 21건. 기존 시험 2,187건은 baseline(알림 없음).
- 기업 매칭 수정 이력: SDGR 은 CT.gov 에서 `Schrödinger`(움라우트) 로만 검색됨 / LLY 는 자회사 `Loxo Oncology` 별도 검색 / ABCL 검색 결과 8건 중 6건은 Lilly 주관 → 리드 스폰서 필터로 제외.
- 신규 시험 판정: **최초 등록일(StudyFirstPostDate)이 30일 이내**인 것만 `trial_new`. 기존 시험은 baseline 후 상태·결과·단계·완료일·등록인원 변경 시 `trial_changed`.

## 6. 미해결·미확인 (재개 시 먼저 볼 것)

1. **FMP 실적 일정 0건** — 6개 기업 모두 90일 내 일정 없음으로 나옴(LLY 는 보통 2월 초 발표라 의심). 요금제 제한 가능성(FMP 커넥터에서 "상위 요금제 필요" 거부 확인). 다음 실행부터 raw artifact 에 `total_rows` 가 기록되므로 그것으로 구분.
2. **Notion 실제 쓰기 미실행** — publish 의 Notion API 호출(`pipeline/publish.py` `Notion` 클래스, API 버전 2022-06-28)은 실호출 검증 전. NOTION_TOKEN 통합이 Events DB 에 연결돼 있어야 함.
3. **검증기 한계** — 한 자리 숫자는 원문 어딘가에 같은 숫자가 있으면 통과(예: "3종").
4. **PubMed `[ad]` 범위가 넓음** — 회사 소속 저자가 참여한 무관 논문도 잡힘(예: 구제역 항체 논문). LLY 는 키워드(tirzepatide/donanemab)로 좁혀 둠.
5. **SEC 8-K 첨부** — EX-99 는 파일명(`ex99*`)으로 찾음. 원문은 15,000자에서 잘림 → 잘린 뒤의 숫자는 검증기가 차단할 수 있음.
6. CT.gov 호출 제한(약 50회/분)은 문서 미확인 → 페이지 사이 1.3초 대기로 보수 운영.

## 7. 재개 방법

### LLM 단계 대안 (Hermes 대신)
LLM 단계의 입출력 계약은 단순하다: `data/pending/events.json` 을 읽고 `data/pending/classified.json`(JSON 배열)을 main 에 올리면 publish 가 자동 실행된다. 형식은 `prompts/classify.md`.
- **A. Actions 안에서 LLM API 직접 호출**: collect 다음 단계로 Claude API 호출 스크립트 추가(키는 Actions secret). 로컬 의존 0, 호출 비용 발생.
- **B. Hermes 재사용**: `docs/operations/hermes-runbook.ko.md` 의 "Hermes 설정" 절 그대로(토큰 발급 → `~/.hermes/.env` → `terminal.env_passthrough` → `hermes cron create`). 미검증: cron 작업의 터미널(curl) 권한, config.yaml 형식.
- **C. LLM 없이 운영**: publish 예비 실행만으로 전부 `미분류` 기록 → 사람이 Notion 에서 직접 판정.

### 재개 체크리스트
0. **10장의 수집 기준부터 다시 정한다.** 기준이 정해지기 전에는 워크플로를 켜지 않는다.
1. LLM 단계 방식(아래 A/B/C)을 먼저 정한 뒤 Actions → collect / publish 를 Enable.
2. `data/pending/` 이 남아 있으면 Actions → publish → Run workflow 로 먼저 처리(안 하면 collect 가 "pending 미처리"로 실패).
3. Actions → collect → Run workflow → 로그의 출처별 `ok` / `확인 불가` 확인. 비밀값 만료 여부 확인.
4. 6장 1·2번(FMP, Notion 쓰기) 먼저 검증.
5. LLM 단계 방식(7장 A/B/C) 결정 후 구현·등록.

## 8. 파일 지도

| 경로 | 내용 |
|---|---|
| `config/watchlist.yaml` | 기업 목록(ticker, CIK, 스폰서·별칭, PubMed 검색어). `active` 로 켜고 끔 |
| `pipeline/sources.py` | 출처별 수집기 |
| `pipeline/collect.py` | 수집·diff → `data/pending/` |
| `pipeline/validate.py` | LLM 출력 검증기 |
| `pipeline/publish.py` | 검증 → Notion → state → `data/runs/` 보관 |
| `prompts/classify.md` | LLM 분류 지침 |
| `.github/workflows/collect.yml`, `publish.yml` | 예약 실행 |
| `state/state.json` | 처리 완료 이벤트·시험 스냅샷 (Actions 가 커밋, 첫 publish 전이라 아직 없음) |
| `data/pending/` | 분류 대기 데이터 (현재 21건) |
| `docs/operations/hermes-runbook.ko.md` | 운영 절차·Hermes 설정·장애 대응 |

## 9. 외부 리소스

- Notion Events DB: `0c6fd16a-3b7a-4a6e-a01f-efa336154bea` (Biotech Watchlist 메인 페이지 하위). 현재 0행.
- GitHub Actions secrets: `SEC_USER_AGENT`, `FMP_API_KEY`, `NOTION_TOKEN` (값은 저장소에 없음).
- 원본 API 응답: 각 collect 실행의 Artifacts (90일 보관).

## 10. 중단 사유 상세: 수집 기준이 애매한 지점

재개하려면 아래 항목마다 "무엇을, 왜 알릴지"를 먼저 결정해야 한다. 현재 코드의 동작과 문제를 함께 적는다.

| 항목 | 현재 동작 (코드) | 애매한 점 / 관찰된 문제 |
|---|---|---|
| "새 임상시험" 정의 | 최초 등록일이 30일 이내인 시험만 `trial_new`. 그 외 기존 시험은 알림 없이 기억(baseline) | 등록은 오래됐지만 최근 내용이 바뀐 시험(예: ABCL575 NCT07108894, 최초 2025-08, 갱신 2026-12-08)은 첫 실행에서 알리지 않음. "갱신일 30일 이내"로 하면 LLY 첫 실행 148건으로 소음 |
| 임상 "변경" 정의 | status / phase / primary_completion / enrollment / has_results 중 하나라도 바뀌면 `trial_changed` | 등록 인원 숫자 수정 같은 경미한 변경과 결과 공개 같은 중대한 변경이 같은 등급. 어떤 변경을 알릴지 미정 |
| 스폰서 범위 | 리드 스폰서만. 예외: CRSP 는 Vertex 주관 공동개발 포함, LLY 는 자회사 Loxo 포함 | 기업마다 예외가 생김. "회사가 관여한 시험" 의 기준(리드/협력/자회사/공동개발)이 일관되지 않음 |
| 논문 | PubMed 소속기관(`[ad]`) 검색, 등록일 30일 이내 | 회사 소속 저자가 한 명만 있어도 잡힘 → 파이프라인과 무관한 논문 포함(예: ABCL 구제역 항체 논문). LLY 만 키워드로 좁혀 기준이 기업마다 다름 |
| 공시 | 8-K / 8-K/A 전부 (Item 무관) | 주총 결과(5.07)·첨부만(9.01) 같은 형식적 공시도 모두 후보. 어떤 Item 을 볼지 미정 |
| 실적 일정 | FMP 90일 내 다음 실적일 | 12/10 실행에서 6개 기업 모두 0건 — 데이터 문제(요금제 의심)로 기준 검증 자체를 못 함 |
| 수집 창 | 매 실행 최근 30일 + 이미 기록한 것 제외 | 실행 간격(2~3일)보다 훨씬 길어 첫 실행 이후엔 의미가 약함. 적정 창 미정 |
| 볼륨 | 6개 기업 첫 실행 21건, 그중 LLY 17건 | 대형사(LLY) 한 곳이 대부분을 차지. 기업별 상한·필터 필요 여부 미정 |

**제안 (재개 시 출발점):** 기업별로 "추적할 자산(프로그램·NCT 목록)" 을 먼저 정하고, 그 자산에 연결된 이벤트만 수집하는 방식(자산 중심)으로 바꾸는 것을 검토. 현재는 회사 이름 중심이라 범위가 넓고 기업마다 예외가 생김. Notion 기업 페이지의 Entity Card `핵심 자산·코드명` 이 그 목록의 자리(현재 ABCL 만 채워짐).
