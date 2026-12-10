# BioWatch 파이프라인 실행 절차 (로컬 PC · Hermes)

## 1. 최초 설치 (터미널에 한 줄씩 복붙)

```bash
git clone -b claude/eloquent-fermi-hczpew https://github.com/zqvo04/BioWatch.git ~/BioWatch   # main 반영 전까지 작업 브랜치 사용
```
```bash
cd ~/BioWatch && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
```bash
cp .env.example .env
```
그다음 `.env` 를 열어 `SEC_USER_AGENT`(이름 + 연락 이메일), `FMP_API_KEY`, `NOTION_TOKEN` 입력. `.env` 는 git 에 올라가지 않는다.

설치 확인 (전부 passed 여야 함):
```bash
cd ~/BioWatch && .venv/bin/python -m pytest -q
```

## 2. 수동 1회 실행 (Notion 쓰기 없이)

```bash
cd ~/BioWatch && .venv/bin/python -m pipeline collect
```
출력된 폴더(`data/runs/<시각>/`)의 `events.json` 을 LLM 단계로 분류 → `classified.json` 저장 (아래 3의 2단계).
```bash
cd ~/BioWatch && .venv/bin/python -m pipeline publish --dry-run
```
`--dry-run` 은 Notion 에 쓰지 않고 `notion_payload.json` 파일만 만든다. 실제 쓰기는 `--dry-run` 을 빼면 된다 (G5 승인 후).

## 3. Hermes cron 작업 프롬프트 (월·수·금, 예: UTC 13:00)

Hermes 에 아래 지시를 cron 작업으로 등록한다. (Hermes 의 cron 등록 명령은 이 문서에서 확인 불가 — Hermes 설정 방식에 맞춰 입력)

```
작업 폴더 ~/BioWatch 에서 순서대로 실행하라.
1) `.venv/bin/python -m pipeline collect` 실행. 마지막 줄에 출력된 폴더를 RUN 이라 한다.
2) prompts/classify.md 를 읽고 그 지시대로 RUN/events.json 만 근거로 분류해 RUN/classified.json 을 저장하라.
   events.json 의 events 가 빈 배열이면 이 단계는 건너뛴다. 실패하면 파일을 만들지 말고 다음 단계로.
3) `.venv/bin/python -m pipeline publish --run RUN` 실행.
4) 3의 출력이 비어 있지 않으면 그 내용을 그대로 나에게 알림으로 보내라. 비어 있으면 알리지 마라.
   종료 코드가 0이 아니면 출력 전체를 "BioWatch 오류" 제목으로 보내라.
5) `git add data && git commit -m "data: run RUN" && git push` 실행 (수집 원본 날짜별 보관).
숫자·임상 데이터를 직접 만들거나 고치지 마라. 파일 내용 수정은 2단계의 classified.json 작성뿐이다.
```

## 4. G5 전에 Notion Events DB 에 추가할 필드 (G2 승인분)

| 필드 | 유형 | 옵션 |
|---|---|---|
| Collected At | Date | (시간 포함) |
| Event Type | Select | 8-K, 8-K/A, trial_new, trial_changed, earnings_scheduled, earnings_moved, paper |
| Classification | Select | LLM완료, 미분류, 검증실패 |

URL 필드 설명은 "dedup key = Identifier" 로 변경.

## 5. 상태 파일

- `state/state.json`: 이미 쓴 이벤트(`seen`)와 시험·실적일 스냅샷. **로컬 PC 에만 있음 (git 제외). 지우면 지난 30일 이벤트가 다시 후보가 됨** (Notion 쪽 Identifier 중복 검사로 2중 기록은 막힘).
- 기업 추가·삭제: `config/watchlist.yaml` 의 `active` 만 바꾼다.
