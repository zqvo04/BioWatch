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

**5) 수집 시험**: 저장소 → Actions → collect → Run workflow. 끝나면 로그에서 출처별 `ok (N건)` / `확인 불가` 확인.

## Hermes 설정 (Nous Research Hermes Agent 기준)

PC 에 남는 것: `~/.hermes/.env` 토큰 1줄, `~/.hermes/config.yaml` 3줄, Hermes 자체의 실행 기록(아래 '로컬 디스크' 참고).

1) 토큰 저장: `nano ~/.hermes/.env` → 맨 아래 `BIOWATCH_GITHUB_TOKEN=토큰` → Ctrl+O, Enter, Ctrl+X
2) 예약 작업에 토큰 전달 허용 (Hermes 비밀값은 cron 에 자동 전달되지 않음): `nano ~/.hermes/config.yaml`
```yaml
terminal:
  env_passthrough:
    - BIOWATCH_GITHUB_TOKEN
```
   그다음 `hermes gateway restart`
3) 등록 (월·수·금 UTC 14:00 = KST 23:00, `--deliver` 는 쓰는 알림 채널로):
```bash
hermes cron create "0 14 * * 1,3,5" "BioWatch 분류 작업. 터미널에서 curl 로 GitHub REST API 만 사용하라. 임시 파일은 /tmp 에만 만들고 끝나면 지워라. 토큰은 환경변수 BIOWATCH_GITHUB_TOKEN 이며 값은 절대 출력하지 마라. 모든 요청 헤더: Authorization: Bearer \$BIOWATCH_GITHUB_TOKEN 과 X-GitHub-Api-Version: 2022-11-28. API 주소: https://api.github.com/repos/zqvo04/BioWatch/contents
1) GET API/data/pending/classified.json 결과가 200 이면 [SILENT] 만 답하고 종료.
2) GET API/data/pending/events.json (헤더 Accept: application/vnd.github.raw+json). 404 이거나 events 배열이 비어 있으면 [SILENT] 만 답하고 종료.
3) GET API/prompts/classify.md (같은 Accept 헤더) 를 읽고 그 지시대로 events.json 만 근거로 분류 결과 JSON 배열을 만들어라.
4) PUT API/data/pending/classified.json, 본문 JSON 필드: message = llm: classify 와 run_id, branch = main, content = 분류 결과 JSON 을 UTF-8 로 base64 인코딩한 값. 응답 코드가 201 이 아니면 응답 전문을 BioWatch 오류 로 보고하라.
5) 최종 답변: 첫 줄 BioWatch run_id 신규 N건 (Notion 기록은 GitHub Actions 가 진행). 이어서 이벤트마다 한 줄씩 [priority] ticker title. High 는 why_relevant 도 붙여라.
숫자와 임상 데이터를 만들거나 고치지 마라." --name biowatch-classify --timezone UTC --deliver telegram
```
4) 확인·즉시 실행: `hermes cron list` → `hermes cron run biowatch-classify`

### 로컬 디스크

| 남는 것 | 크기 | 줄이는 방법 |
|---|---|---|
| 토큰·설정 줄 | 수십 바이트 | — |
| `/tmp` 임시 파일 | 회당 수십 KB, 작업 끝에 삭제 지시 + 재부팅 시 OS 가 삭제 | — |
| Hermes 실행 출력 `~/.hermes/cron/output/` | 회당 수 KB (추정). `[SILENT]` 이어도 저장됨(문서) | 가끔 `hermes cron runs` 확인 후 폴더 정리 |
| Hermes 대화 기록(세션) | 확인 불가 — events.json 이 LLM 입력에 들어가므로 회당 수십 KB 수준 예상 | Hermes 세션 보존 설정 확인 |

## 장애 대응

| 증상 | 원인 | 조치 |
|---|---|---|
| GitHub 메일 "collect failed" | 일부 출처 `확인 불가` (키 누락·차단 등) | Actions → collect 로그의 `확인 불가` 줄 확인. 나머지 출처는 정상 기록됨 |
| GitHub 메일 "publish failed" | 검증 실패(LLM 이 원본에 없는 숫자·ID 작성) 또는 Notion 오류 | 로그 확인. 검증 실패분은 `data/runs/<id>-validation-failed/` 에 보관되고 다음 수집 때 다시 후보가 됨 |
| collect 가 "pending 미처리" 로 실패 | 이전 회차가 publish 안 됨 | Actions → publish → Run workflow 수동 실행 후 collect 재실행 |
| 기업 추가·삭제 | — | `config/watchlist.yaml` 의 `active` 만 수정 |
