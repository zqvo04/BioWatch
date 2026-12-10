# BioWatch 운영 절차 (GitHub Actions 수집·기록 + Hermes LLM)

PC 에는 아무것도 설치하지 않는다. Hermes 에 GitHub 토큰 1개만 둔다.

## 흐름 (월·수·금)

| 시각 (UTC / KST) | 누가 | 하는 일 |
|---|---|---|
| 13:00 / 22:00 | Actions `collect` | 수집 → 새 이벤트가 있으면 `data/pending/events.json` 커밋. 출처 실패 시 워크플로 실패 → GitHub 메일 |
| 14:00 / 23:00 | Hermes | `events.json` 읽기 → 분류 → `data/pending/classified.json` 업로드 → 요약 알림 |
| 업로드 즉시 | Actions `publish` | 검증 → Notion 기록 → `data/runs/<시각>/` 로 보관. 검증 실패 시 Notion 쓰기 없음 + 워크플로 실패 → GitHub 메일 |
| 18:00 / 03:00 | Actions `publish` (예비) | Hermes 가 안 올렸으면 '미분류'로 Notion 기록 |

- 수집 원본: 이벤트별 원문은 `data/runs/` 에 영구 보관(git). API 전체 응답은 각 `collect` 실행의 Artifacts 에 90일 보관.
- 상태(`state/state.json`, 이미 기록한 이벤트·시험 스냅샷)는 Actions 가 커밋. 손으로 지우지 말 것.

## 1회 설정 (GitHub 웹 화면에서)

**1) 코드가 main 에 있어야 한다.** GitHub 예약 실행은 기본 브랜치(main)에서만 동작한다.

**2) Actions 비밀값 등록**: 저장소 → Settings → Secrets and variables → Actions → New repository secret

| Name | 값 |
|---|---|
| `SEC_USER_AGENT` | `BioWatch research 본인이메일` |
| `FMP_API_KEY` | FMP 키 |
| `NOTION_TOKEN` | Notion 통합 토큰 |
| `NCBI_API_KEY` | (선택) |

**3) Notion 연결**: Events DB 페이지 → `···` → 연결 추가 → 위 통합 선택.

**4) Hermes 용 GitHub 토큰 만들기**: github.com → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token
- Repository access: Only select repositories → `zqvo04/BioWatch`
- Permissions → Repository permissions → **Contents: Read and write** (나머지는 기본값)
- 만든 토큰을 Hermes 의 비밀값 파일(예: `~/.hermes/.env`)에 `BIOWATCH_GITHUB_TOKEN=...` 로 직접 저장. 대화창에 붙여넣지 말 것.

**5) 수집 시험**: 저장소 → Actions → collect → Run workflow. 끝나면 로그에서 출처별 `ok (N건)` / `확인 불가` 확인.

## Hermes 예약 작업 지시문 (월·수·금 UTC 14:00 = KST 23:00)

```
BioWatch 이벤트 분류 작업. GitHub REST API 만 사용하고 파일을 내 컴퓨터에 남기지 마라.
토큰은 BIOWATCH_GITHUB_TOKEN. 모든 요청에 헤더 Authorization: Bearer <토큰>, X-GitHub-Api-Version: 2022-11-28.
API = https://api.github.com/repos/zqvo04/BioWatch/contents

1) GET {API}/data/pending/classified.json → 200 이면 이미 처리됨: 아무것도 하지 말고 종료.
2) GET {API}/data/pending/events.json (헤더 Accept: application/vnd.github.raw+json)
   → 404 면 새 이벤트 없음: 알리지 말고 종료. events 배열이 비어 있어도 종료.
3) GET {API}/prompts/classify.md (Accept: application/vnd.github.raw+json) 를 읽고,
   그 지시대로 events.json 만 근거로 분류 결과 JSON 배열을 만들어라.
4) PUT {API}/data/pending/classified.json
   본문 JSON: {"message": "llm: classify <events.json 의 run_id>", "branch": "main",
              "content": <분류 결과 JSON 을 UTF-8 → base64 인코딩한 문자열>}
   응답이 201 이 아니면 응답 전문을 "BioWatch 오류" 제목으로 나에게 알려라.
5) 나에게 요약을 보내라: 첫 줄 "BioWatch <run_id>: 신규 N건 (Notion 기록은 GitHub Actions 가 진행)",
   이어서 이벤트마다 "- [priority] ticker title" 한 줄. priority 가 High 인 것은 why_relevant 도 붙여라.
숫자·임상 데이터를 만들거나 고치지 마라. 네가 쓰는 파일은 classified.json 하나뿐이다.
```

## 장애 대응

| 증상 | 원인 | 조치 |
|---|---|---|
| GitHub 메일 "collect failed" | 일부 출처 `확인 불가` (키 누락·차단 등) | Actions → collect 로그의 `확인 불가` 줄 확인. 나머지 출처는 정상 기록됨 |
| GitHub 메일 "publish failed" | 검증 실패(LLM 이 원본에 없는 숫자·ID 작성) 또는 Notion 오류 | 로그 확인. 검증 실패분은 `data/runs/<id>-validation-failed/` 에 보관되고 다음 수집 때 다시 후보가 됨 |
| collect 가 "pending 미처리" 로 실패 | 이전 회차가 publish 안 됨 | Actions → publish → Run workflow 수동 실행 후 collect 재실행 |
| 기업 추가·삭제 | — | `config/watchlist.yaml` 의 `active` 만 수정 |
