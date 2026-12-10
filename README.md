# BioWatch

> **원문 리서치 → 전공 학습 → 바이오테크 기업 해석 → 근거 기반 블로그 발행**을 연결하는 개인 바이오테크 리서치 프로젝트입니다.

BioWatch는 자동 매수·매도 또는 자동 결론 시스템이 아닙니다. 논문, 임상시험, 규제 자료, 기업 공시와 IR 자료를 **사용자가 직접 읽고**, 사실·해석·한계·반증 조건을 기록하며, 이를 바탕으로 재현 가능한 블로그 글을 작성하기 위한 장기 운영체계입니다.

## 시작 순서

처음에는 자동화나 유료 데이터 API보다 다음 세 가지를 먼저 완성합니다.

1. [`Research Charter`](docs/templates/research-charter.ko.md)를 채워 전공 초점·커버리지·글쓰기 원칙을 확정합니다.
2. [`첫 10일 실행 체크리스트`](docs/operations/first-10-days-checklist.ko.md)에 따라 원문 판독 카드 4개와 첫 글 초안 1개를 만듭니다.
3. [`최종 프로젝트 로드맵`](docs/roadmap/final-project-roadmap.ko.md)을 기준으로 리서치·학습·기업 해석·발행 시스템을 단계적으로 확장합니다.

## 문서 구조

| 경로 | 역할 |
|---|---|
| [`docs/roadmap/final-project-roadmap.ko.md`](docs/roadmap/final-project-roadmap.ko.md) | 원문 학습, 기업 분석, 블로그 발행을 통합한 최종 장기 로드맵 |
| [`docs/roadmap/api-cost-and-roles.ko.md`](docs/roadmap/api-cost-and-roles.ko.md) | 공식 데이터 API, 비용 구조, Notion·GitHub·사용자 역할 분담 |
| [`docs/roadmap/initial-system-concept.ko.md`](docs/roadmap/initial-system-concept.ko.md) | BioWatch 초기 시스템 개념, 데이터 모델, 구현 단계 |
| [`docs/templates/research-charter.ko.md`](docs/templates/research-charter.ko.md) | 커버리지·학습 목표·글쓰기 규칙을 정하는 시작 템플릿 |
| [`docs/operations/first-10-days-checklist.ko.md`](docs/operations/first-10-days-checklist.ko.md) | 첫 10일의 최소 실행 계획 |

## 역할 분담

| 주체 | 책임 |
|---|---|
| **사용자** | 원문 판독, 중요도·해석·반증 조건·가설·글의 최종 문장과 발행 승인 |
| **Notion** | Research Inbox, Evidence Card, Concept Map, Company/Program Dossier, 글감·초안 관리 |
| **GitHub** | 수집 규칙, 코드, 테스트, 실행 로그, 발행된 콘텐츠와 변경 이력 관리 |
| **공식 원문 데이터원** | 논문·임상·규제·공시·IR의 검증 가능한 근거 제공 |

## 운영 원칙

모든 핵심 주장에는 원문 출처와 자료 기준일을 연결합니다. 사실·해석·개인 의견을 명확히 구분하며, 가설을 바꿀 때는 기존 판단을 지우지 않고 변경 이유와 새 근거를 기록합니다. 투자 또는 의료 주제의 블로그 글은 교육·리서치 목적임을 명시하고, 이해상충과 정정 내역을 투명하게 공개합니다.

## 워치리스트 이벤트 파이프라인

워치리스트 기업(`config/watchlist.yaml`)의 SEC 8-K, ClinicalTrials.gov 변경, FMP 실적 일정, PubMed 논문을 수집해 Notion Events DB 에 `미확인` 상태로 기록합니다. 사실(날짜·수치·ID)은 코드만 기록하고, LLM 은 중요도·의미 해석만 담당하며, 원본에 없는 숫자·ID 가 LLM 출력에 있으면 Notion 쓰기를 전부 중단합니다.

| 단계 | 실행 위치 | 코드 |
|---|---|---|
| 수집·diff (월·수·금 UTC 13:00) | GitHub Actions `collect` | `pipeline/collect.py`, `pipeline/sources.py` |
| 중요도·해석 (UTC 14:00) | Hermes 예약 작업 (GitHub API 로 읽고 쓰기) | `prompts/classify.md` |
| 검증·Notion 기록 | GitHub Actions `publish` | `pipeline/validate.py`, `pipeline/publish.py` |

**현재 중단 상태 (최종 결정) — 재개 시 [`docs/HANDOFF.ko.md`](docs/HANDOFF.ko.md) 먼저 확인.**

운영 절차·설정·장애 대응: [`docs/operations/hermes-runbook.ko.md`](docs/operations/hermes-runbook.ko.md). 로컬 PC 설치는 필요 없습니다 (`.env.example` 은 개발·테스트용).

---

이 저장소는 BioWatch 프로젝트의 장기 기준 문서와 구현 이력을 함께 보관합니다.
