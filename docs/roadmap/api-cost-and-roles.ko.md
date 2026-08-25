# BioWatch API·비용·역할 설계

> **핵심 결론:** BioWatch의 초기 비용은 데이터 구독료가 아니라 **사용자의 판독 시간을 절약하되 판단을 대체하지 않는 설계**에 달려 있습니다. 미국 상장 바이오테크 30~100개를 대상으로 논문·임상·규제·공시의 **원문 링크와 메타데이터만 후보로 수집**하는 구조는 공공·공식 API 중심으로 월 **추가 데이터비용 $0**에서 시작할 수 있습니다. 유료 뉴스·전사·추정치 API는 사용자의 판독 흐름이 정착된 뒤에만 선택적으로 도입합니다.

## 1. 분석 기준과 전제

이 문서는 BioWatch를 자동 매매·자동 추천 시스템이 아닌 **개인 리서치 운영체계**로 전제합니다. 자동화의 출력은 ‘읽을 가치가 있을 수 있는 원문 후보’이고, 중요도·해석·가설·결론은 사용자가 직접 확정합니다. 따라서 비용 비교도 ‘가장 많은 데이터를 받는가’가 아니라 ‘공식 근거 링크를 놓치지 않되 라이선스·중복·노이즈를 통제하는가’를 기준으로 합니다.

비용 계산은 다음의 보수적 운영 가정을 사용했습니다. 월 22회 평일 실행, 미국 상장 바이오테크 기업 중심, 논문·SEC 공시는 평일마다, 임상·FDA 데이터는 주 1회 확인합니다. PubMed는 기업당 검색과 신규 항목 상세 조회의 2회 요청으로 계산했습니다. 실제 호출량은 기업의 별칭 수, 파이프라인 수, 검색어 설계에 따라 달라지므로 아래 수치는 **용량 검증용 운영 가정**입니다.

| 항목 | MVP 가정 | 확장 가정 | BioWatch의 목적 |
|---|---:|---:|---|
| 관심 기업 | 30개 | 100개 | 기업·자산·적응증별 원문 후보 탐색 |
| 월 실행일 | 22일 | 22일 | 평일 1회 수집, 사용자 검토는 필요 시 수행 |
| 문헌·공시 수집 | 평일 | 평일 | 신규 논문·공시·IR 변화의 후보화 |
| 임상·규제 수집 | 주 1회 | 주 1회 | 시험 레코드와 라벨·안전성·리콜 관련 변화 확인 |
| 자동 처리 범위 | URL·메타데이터·중복키 | 동일 | 사용자 해석·중요도·가설은 자동 작성하지 않음 |

## 2. 원문 우선 데이터 소스 설계

BioWatch는 뉴스 API 하나에 의존하지 않습니다. **논문·임상·규제·공시마다 가장 가까운 원문 데이터원을 따로 사용**하고, 일반 뉴스는 보조적 발견 채널로만 둡니다. SEC는 API 키 없이 제출 이력과 XBRL 데이터를 JSON으로 제공하며, 갱신도 공시 전파 시점에 이뤄집니다.[1] NCBI E-utilities는 PubMed를 포함한 Entrez 데이터베이스에 구조화된 검색·조회 인터페이스를 제공합니다.[2]

| 리서치 영역 | 1차 소스·접근 방식 | 자동으로 가져올 필드 | 사용자에게 남길 판단 | 비용·제약 |
|---|---|---|---|---|
| **논문·초록** | PubMed / NCBI E-utilities의 `ESearch → ESummary`, 필요 시 `EFetch` | PMID, DOI, 제목, 저자, 저널, 출판일, 초록 링크, 검색 매칭어 | 실제 관련성, 연구 설계·표본·endpoint·한계, 기업 가설 영향 | 공공 API. 키 없이 IP당 초당 3회, 키 사용 시 기본 초당 10회 상한입니다.[3] 전문 전체를 무단 저장하지 않고 메타데이터·링크 중심으로 운영해야 합니다.[3] |
| **임상개발** | ClinicalTrials.gov Data API v2의 sponsor·intervention·NCT ID 검색 | NCT ID, 단계, 상태, 적응증, sponsor, 주요 endpoint, enrollment, 업데이트 일자 | 프로그램 귀속, 임상적 의미, 경쟁 시험 대비 차이, 재확인 날짜 | 공공 API. 상업 요금제가 아니라 공개 레코드 검색·다운로드 기능을 제공하므로 v1에서는 주 1회 저속 폴링을 기본값으로 둡니다.[4] |
| **규제·안전성** | openFDA의 drug label·event·enforcement 등 목적별 endpoint, 필요 시 원 규제 문서 링크 | 제품명, 이벤트 유형, 레이블·리콜·안전성 레코드 식별자, 갱신 시점 | 인과성·중요도, 허가 상태의 실제 변화 여부, 원문 검증 | API 키는 무료입니다. 키 사용 시 분당 240회·일 120,000회, 미사용 시 일 1,000회가 기본 상한입니다.[5] openFDA 자체가 임상·의료 의사결정용으로 검증된 데이터가 아니라는 고지를 포함하므로 원문 확인이 필수입니다.[6] |
| **공시·실적** | SEC EDGAR `submissions` API로 새 8-K·10-Q·10-K·S-3 등 탐지, 원문 HTML/첨부문서로 연결 | CIK, form, filing/period date, accession number, primary document URL, XBRL 핵심 태그 | GAAP/비GAAP 구분, 현금·runway·가이던스 의미, 실제 촉매성, 가설 영향 | API 키·인증 불필요입니다.[1] 자동 접근은 선언된 User-Agent와 초당 10회 이하를 지켜야 합니다.[7] |
| **회사 IR·보도자료** | 회사별 IR RSS 또는 공식 IR 페이지를 `source registry`에 등록 | 제목, 발표일, 원문 URL, 회사·프로그램 연결 후보 | PR성 문장과 신규 사실의 구분, 경영진 주장 검증, 후속 문서 선택 | 통일된 글로벌 무료 API가 없으므로 기업별 RSS/URL을 설정합니다. RSS가 없으면 자동화를 강제하지 않고 수동 URL 추가를 허용합니다. |
| **실적발표·콜 자료** | 회사 IR의 earnings release·slide·webcast·8-K exhibit 우선 | 발표일, release/slide URL, webcast URL, 관련 8-K link | 가이던스·현금활주로·파이프라인 우선순위·Q&A의 의미 | 전사본은 유료·라이선스 제약이 흔하므로 v1에는 원문 링크만 관리합니다. 숫자는 뉴스가 아니라 공식 공시·릴리스에서 확인합니다.[8] |
| **일반 뉴스 — 선택** | 공개 티커 뉴스 API 또는 신뢰할 수 있는 매체의 원문 링크 | 제목, 출처, URL, 발행일, 티커 | 원문·공시로 승격할 가치, 중복 기사 제거 | 보조 채널입니다. 기사 전문 저장·재배포는 라이선스 문제를 만들 수 있으므로 v1에서는 URL·제목·출처만 보존합니다. |

### 2.1 비용을 낮추는 수집 순서

매일 모든 문서를 다운로드하는 방식은 비용도 높고 사용자의 읽기 큐도 망가뜨립니다. BioWatch는 먼저 변경 여부만 탐지하고, 새 후보만 상세 메타데이터를 가져온 뒤 Notion의 Inbox에 단 한 번 생성합니다. 본문 전문은 사용자가 링크를 열어 읽습니다.

```mermaid
flowchart LR
    A[GitHub의 관심목록·소스 규칙] --> B[공식 API·IR RSS의 변경 탐지]
    B --> C{신규 source_key 인가?}
    C -->|아니오| D[실행 로그에 중복 처리 기록]
    C -->|예| E[메타데이터·원문 링크·증거 유형 생성]
    E --> F[Notion Research Inbox에 후보 추가]
    F --> G[사용자가 원문 판독]
    G --> H[사실·해석·반증 조건·다음 행동 기록]
    H --> I[Notion Dossier와 가설 이력 갱신]
```

`source_key`는 우선순위에 따라 `DOI`, `PMID`, `NCT ID`, `SEC accession number`, `공식 URL의 정규화 해시`를 사용합니다. 이 값은 같은 자료를 여러 검색어·여러 데이터원에서 발견해도 Inbox 항목을 하나만 만들도록 합니다.

## 3. 선택형 상용 API 비교: 지금은 사지 않아도 되는 것

유료 API는 ‘원문을 더 잘 읽게 해주는가’보다 ‘공식 소스로 얻지 못하는 데이터가 실제로 반복적인 병목인가’로 판단해야 합니다. 예를 들어 정형화된 재무 데이터·뉴스·캘린더를 한 곳에서 받고 싶다면 FMP의 Starter는 연간 결제 기준 월 $22이며, 미국 데이터·연간 fundamentals·금융 뉴스 등을 제공합니다. 전사본까지 필요하면 해당 사업자의 Ultimate는 월 $149로 제시됩니다.[9] 반면 Finnhub의 무료 개인용 구간은 분당 60회이며, All-in-One은 월 $3,500로 큰 폭의 비용 상승이 발생합니다.[10] Alpha Vantage의 무료 표준 사용량은 일 25회이고, 다음 유료 단계는 월 $49.99입니다.[11]

| 선택지 | 포함 가치 | 월 표시 가격 | BioWatch v1 적합성 | 판단 |
|---|---|---:|---|---|
| **공식·공공 API 묶음** | PubMed, ClinicalTrials.gov, openFDA, SEC EDGAR, 회사 IR 원문 | **$0 추가** | 매우 높음 | **기본 선택.** 원문 후보 탐지와 사용자의 직접 판독에 충분합니다. |
| **FMP Starter** | 정형 재무·일정·뉴스를 한 API로 간소화 | $22, 연간 결제 기준 | 중간 | SEC 파싱·IR 링크 관리가 반복적으로 부담일 때만 도입합니다. 공식 공시 검증을 대체하지는 않습니다.[9] |
| **FMP Ultimate** | 전사본과 더 넓은 데이터 범위 | $149, 연간 결제 기준 | 낮음 | 전사본이 실제 리서치 병목임이 확인된 뒤 검토합니다. 첫 단계에는 과도합니다.[9] |
| **Alpha Vantage 유료** | 높은 호출 한도와 일부 프리미엄 기능 | $49.99부터 | 낮음 | 가격·기술지표가 BioWatch의 핵심이 아니라면 우선순위가 낮습니다.[11] |
| **Finnhub All-in-One** | 글로벌 데이터·뉴스·공시 등 폭넓은 범위 | $3,500 | 매우 낮음 | 개인 BioWatch에는 비용 대비 과합니다. 무료 개인용은 별도 라이선스·범위를 확인한 실험 용도로만 고려합니다.[10] |
| **라이선스 뉴스 API** | 실시간 기사 발견·감성·재배포 권한 가능 | 공급자별 상이 | 보류 | 기업 공식 자료와 규제·공시 원문으로 해결되지 않는 발견 누락이 검증된 후에만 도입합니다. |

> **판단 기준:** 뉴스 API가 있다고 해서 신뢰도 높은 바이오테크 리서치가 되는 것은 아닙니다. BioWatch에서 일반 뉴스는 ‘확인할 원문을 찾는 단서’일 뿐이고, 실적 수치·규제 상태·임상 데이터는 원 공시·규제 문서·시험 레코드로 되돌아가 확인합니다.[8]

## 4. 월간 호출량과 플랫폼 운영비

### 4.1 공식 API 용량 가정

아래 수치는 논문 검색/상세 조회 2회, SEC 평일 1회, ClinicalTrials.gov 주 1회, openFDA 주 1회의 기업당 요청을 합산한 것입니다. 요청은 순차·배치 처리하고, 변화가 없는 항목은 Notion에 쓰지 않습니다.

| 월간 요청 추정 | 30개 기업 MVP | 100개 기업 확장 | 해석 |
|---|---:|---:|---|
| PubMed | 1,320 | 4,400 | 일별 검색 1회 + 신규 결과 메타데이터 1회 가정 |
| SEC EDGAR | 660 | 2,200 | 평일 제출 이력 조회 가정 |
| ClinicalTrials.gov | 120 | 400 | 주 1회 변경 탐지 가정 |
| openFDA | 120 | 400 | 주 1회 보조 점검 가정 |
| **합계** | **2,220** | **7,400** | 월 누적량이며, 요청은 소스별 속도 제한 아래에서 배치 실행 |

PubMed는 키 없이 초당 3회, SEC는 초당 10회가 공개 상한이므로, 위의 일별 요청량은 수십~수백 개 기업 수준에서 **비용보다 저속 큐·재시도·중복 방지 설계**가 더 중요합니다.[3] [7] openFDA도 무료 키의 일일 120,000회 한도보다 한참 낮습니다.[5] ClinicalTrials.gov는 이 문서에서 유료 요금이나 명시적 호출 상한을 확인하지 못했으므로, 과도한 폴링을 하지 않고 주 1회·저속으로 시작하며 실제 응답·정책을 실행 로그로 검증해야 합니다.[4]

### 4.2 GitHub와 Notion의 예상 비용

BioWatch를 비공개 저장소로 운영한다고 가정하면, GitHub Free는 월 2,000분의 표준 실행 시간과 500 MB의 artifact 저장소를 제공합니다.[12] 일 10분 실행이면 월 220분, 일 15분 실행이면 월 330분으로 각각 무료 분량의 **11.0%**와 **16.5%**입니다. 무료 한도를 넘는 Linux 2-core 실행은 분당 $0.006이며, 대용량 원문·PDF를 artifact로 장기 보관하면 저장소 비용이 별도로 발생합니다.[12] [13]

| 비용 항목 | 권장 v1 사용 | 추정 월비용 | 비용 통제 원칙 |
|---|---|---:|---|
| 공공·공식 데이터 API | PubMed·ClinicalTrials.gov·openFDA·SEC | **$0 추가** | 전체 본문 미러링 대신 메타데이터·링크·해시만 저장 |
| GitHub Actions | Linux 표준 실행, 일 10~15분 이내 | **$0 예상** | 2,000분 무료 한도 내 사용, artifact 대신 짧은 JSON 로그를 Git 관리 |
| GitHub 저장소 | 비공개 코드·설정·작은 실행 로그 | **$0 예상** | PDF·영상·대형 데이터 덤프·긴 artifact 보관 금지 |
| Notion 개인 워크스페이스 | 사용자의 Inbox·판독 카드·Dossier | **$0 가능** | 개인 단독 사용 시 Free 플랜은 월 $0이며 데이터베이스를 포함합니다.[14] |
| 유료 데이터 API | 사용자의 병목이 확인된 경우만 | **$22부터 선택적** | FMP Starter 같은 단일 보조 API를 하나만 실험하고 효과를 측정 |
| AI 요약·분석 호출 | v1 미도입 또는 수동 요청형 | **별도** | 자동 요약을 기본 동작으로 두지 않아 비용·과신·원문 이탈을 방지 |

Notion API는 연결당 평균 초당 3회이며, 429/529 응답에 대해 `Retry-After`를 따르는 큐·재시도 설계를 요구합니다.[15] 따라서 Notion은 대규모 원문 아카이브가 아니라 **하루 수십 개 이하의 검토 후보와 사용자의 판독 기록**을 다루는 공간에 적합합니다. 한 번의 요청에는 100개 블록, 전체 페이로드에는 500 KB 등의 크기 한도가 있으므로 원문 PDF나 긴 전문을 API로 밀어 넣지 않습니다.[15]

## 5. Notion · GitHub · 사용자의 역할을 다시 정의하기

세 주체를 같은 일을 하는 복제본으로 만들면 비용·충돌·유지보수만 늘어납니다. 추천 모델은 **Notion은 생각하는 장소, GitHub는 반복 가능한 기계와 감사 로그, 사용자는 연구 책임자**라는 분리입니다.

| 주체 | 맡아야 할 일 | 소유해야 하는 데이터 | 하지 말아야 할 일 |
|---|---|---|---|
| **사용자** | 관심 기업·자산·질문을 선택하고, 원문을 읽고, 중요도·해석·신뢰도·반증 조건·다음 행동을 확정 | 개인 가설, 판단 근거, 리서치 우선순위, 태그 기준 | 자동 수집 결과를 검토 없이 사실·결론으로 승인하지 않음 |
| **Notion** | Research Inbox, 판독 카드, Company Dossier, Program–Indication 관계, 가설 버전, 열린 질문·재검토 큐 | 사용자가 작성·승인한 해석과 작업 상태 | 대용량 원문 아카이브·비밀키·재실행 로그의 유일한 저장소가 되지 않음 |
| **GitHub** | 수집기 코드, 소스 규칙, 관심목록 검증, 일정 실행, 중복키, 실행 로그, 테스트, 비밀값 참조 | 설정 버전, 변경 이력, 작은 구조화 스냅샷, 오류 로그 | 사용자의 사적인 긴 메모·가설을 원치 않게 공개하거나 Notion 값을 덮어쓰지 않음 |

### 5.1 소유권과 동기화 방향

초기에는 양방향 실시간 동기화를 만들지 않습니다. 이 기능은 겉보기에는 편리하지만, 사용자의 메모가 자동화로 덮어써지거나 중복 페이지가 생겼을 때 회복하기 어렵습니다. 대신 `source_key`와 `biowatch_id`를 공통 식별자로 사용하고, 필드별 소유권을 고정합니다.

| 데이터 범주 | 원본 소유자 | 기본 흐름 | 충돌 해결 규칙 |
|---|---|---|---|
| 관심 기업·우선순위·활성 상태 | 사용자/Notion | Notion → GitHub 실행 입력 | Notion 값이 우선이며, 삭제 대신 `inactive` 처리 |
| 코드·검색 규칙·기업 별칭·IR RSS URL | GitHub | GitHub → 수집기 | Pull request/커밋 검토 뒤 적용 |
| 신규 원문 후보 | GitHub 수집기 | GitHub → Notion Inbox | 동일 `source_key`가 있으면 새 카드 대신 연결·로그 추가 |
| 판독 메모·해석·신뢰도·가설 | 사용자/Notion | 외부 자동 덮어쓰기 금지 | Notion 값이 절대 우선 |
| 실행 성공·실패·응답 요약 | GitHub | GitHub에 보존, Notion에는 필요 시 링크 | 로그는 append-only, 실패가 기존 노트를 변경하지 않음 |

### 5.2 사용자의 실제 리서치 루프

사용자가 BioWatch를 켰을 때 받아야 할 것은 ‘오늘 매수할 종목’이 아니라 **오늘 읽을 만한 원문 후보와 지난번의 열린 질문**입니다. Inbox를 열면 자동화는 출처·기업·프로그램·문서 유형·발견일·원문 링크만 제공하고, 사용자는 다음 세 가지를 직접 수행합니다.

| 사용자 단계 | 직접 하는 일 | Notion에 남기는 산출물 |
|---|---|---|
| **분류** | 정말 내 커버리지에 속하는지, 지금 읽을 가치가 있는지 결정 | `읽기/보류/무관`, 우선순위, 연결 기업·프로그램 |
| **판독** | 원문에서 endpoint·숫자·설계·주장·한계를 확인 | 사실 인용, 핵심 표/문장 링크, 신뢰도와 한계 |
| **판단 갱신** | 기존 가설을 지지·약화·보류하는지, 무엇이 반증 조건인지 결정 | Thesis version, 반증 조건, 다음 읽기·확인 날짜 |

> 자동화가 ‘읽을 자료’를 늘릴 수는 있어도, 사용자의 **판독·반증·가설 갱신**을 자동화하면 BioWatch의 목적 자체가 약해집니다. v1의 성공 지표는 수집 건수가 아니라 ‘읽고 판독 카드를 끝까지 작성한 핵심 자료 비율’이어야 합니다.

## 6. 권장 단계별 운영 모델

### Stage A — $0 원문 후보 MVP

처음 2~4주는 10~30개 기업, PubMed·ClinicalTrials.gov·SEC·회사 IR만 사용합니다. 모든 수집은 GitHub의 하루 1회 실행으로 후보를 생성하고, Notion에는 사용자가 검토할 카드만 씁니다. 이 기간에는 유료 뉴스 API·전사본·AI 요약을 구매하지 않습니다.

**완료 기준**은 ‘자료가 많이 쌓였다’가 아닙니다. 기업 5개 이상에서 논문·임상·공시·IR 중 최소 두 유형을 연결하고, 각 유형에서 사용자가 한 번 이상 판독 카드와 가설 갱신을 끝내는 것입니다.

### Stage B — 병목 한 가지에만 비용을 쓰는 확장

한 달의 사용 후, 반복적으로 발생한 병목을 한 가지만 고릅니다. 예를 들어 SEC XBRL과 실적 캘린더 정리가 너무 많은 시간을 쓰게 한다면 월 $22의 FMP Starter를 30일 시험할 수 있습니다.[9] 하지만 전사본을 실제로 매주 읽고 그 비용이 정당화될 때까지 $149 수준의 전사본 패키지는 보류합니다.[9]

| 실제 병목 | 우선 해결법 | 유료 전환 판단 |
|---|---|---|
| 중요한 공시·IR를 놓침 | 기업별 RSS/공식 IR URL과 SEC 폼 필터를 먼저 개선 | 공식 링크 구조로도 누락이 반복될 때만 보조 API 검토 |
| 실적 날짜·기초 재무 정리가 번거로움 | SEC XBRL/회사 릴리스의 정형 추출 강화 | 월간 수작업 시간이 명확히 크고, FMP Starter의 데이터 범위가 맞을 때 |
| 콜 Q&A를 계속 놓침 | webcast/IR archive 링크를 Research Inbox에 넣기 | 전사본을 정기적으로 사용하며 직접 청취 대비 실질 절감이 확인될 때 |
| 뉴스가 너무 많음 | 소스 우선순위·중복키·기업별 키워드 정교화 | 노이즈를 제거한 뒤에도 공식 소스로 설명할 수 없는 발견 공백이 있을 때 |

### Stage C — 안정화와 비용 가드레일

GitHub Actions에는 월 예산을 $0 또는 낮은 상한으로 설정하고, 실행 시간·실패율·Notion 쓰기 수·중복률을 매달 한 번 검토합니다. GitHub는 무료 한도를 넘어선 Linux 2-core 사용분을 분당 $0.006으로 청구하므로, 장시간 PDF 처리나 대규모 재수집은 일반 실행 흐름에서 분리해야 합니다.[13] 장기 보관이 필요한 원문은 원 출처 링크로 남기고, 재현에 필요한 최소 메타데이터·해시·파서 버전만 저장소에 남깁니다.

## 7. 지금 결정하면 좋은 항목

| 결정 | 선택지 | 현재 권고 |
|---|---|---|
| 초기 커버리지 규모 | 10 / 30 / 100개 기업 | **10~30개**로 시작해 검색어·기업 별칭·Inbox 품질을 검증 |
| 최초 소스 | 논문 / 임상 / 공시·IR / 전부 | **PubMed + SEC + 회사 IR**을 기본으로 하고 ClinicalTrials.gov는 주 1회 추가 |
| 뉴스 처리 | 없음 / 링크만 / 전문 저장 | **링크·제목·출처만** 저장하고 원문을 직접 열어 판독 |
| 유료 API | 지금 구매 / 30일 후 판단 | **지금 구매하지 않음.** Stage A 로그로 병목을 확인한 후 한 개만 시험 |
| GitHub 저장소 | `stock-watch` 확장 / 독립 BioWatch | **독립 비공개 BioWatch**. 기술 점수 시스템과 연구 Dossier의 책임을 분리 |
| Notion 연계 | 기존 DB 직접 수정 / 테스트 복제본 | **테스트 복제본**에서 필드 매핑·권한·중복 처리를 확인한 뒤 전환 |

## 8. 다음 구현 순서

첫 구현에서는 유료 API 키를 발급하거나 Notion의 기존 데이터를 바꾸지 않습니다. 우선 Biotech Watchlist의 구조를 읽기 전용으로 확인하고, `Companies`, `Research Inbox`, `Evidence & Notes`의 필드를 매핑합니다. 그 다음 별도 비공개 BioWatch 저장소에 `config/watchlist.yaml`, `config/company_aliases.yaml`, `config/source_registry.yaml`, `state/`, `tests/`를 만들고, PubMed와 SEC의 **dry-run 수집 결과만** 생성합니다. Inbox에 실제로 쓰기 전에 후보의 중복·관련성·URL 안정성을 사용자가 검토합니다.

## References

[1] [SEC — EDGAR Application Programming Interfaces](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

[2] [NCBI — Entrez Programming Utilities Help](https://www.ncbi.nlm.nih.gov/books/NBK25501/)

[3] [NCBI — E-utilities General Introduction and Usage Guidelines](https://www.ncbi.nlm.nih.gov/books/NBK25497/)

[4] [ClinicalTrials.gov — About the API](https://clinicaltrials.gov/data-api/about-api)

[5] [openFDA — Authentication and Standard Limits](https://open.fda.gov/apis/authentication/)

[6] [openFDA — API Overview and Disclaimer](https://open.fda.gov/apis/)

[7] [SEC — Webmaster FAQ: Programmatic Downloads and Maximum Access Rate](https://www.sec.gov/about/webmaster-frequently-asked-questions)

[8] [Company Analysis Playbook — Official Filing and Transcript Source Discipline](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

[9] [Financial Modeling Prep — Pricing Plans](https://site.financialmodelingprep.com/pricing-plans)

[10] [Finnhub — Pricing](https://finnhub.io/pricing)

[11] [Alpha Vantage — Premium Membership](https://www.alphavantage.co/premium/)

[12] [GitHub Docs — GitHub Actions Billing and Included Usage](https://docs.github.com/en/billing/managing-billing-for-github-actions/about-billing-for-github-actions)

[13] [GitHub Docs — Actions Runner Pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing)

[14] [Notion — Pricing](https://www.notion.com/pricing)

[15] [Notion Developers — Request Limits](https://developers.notion.com/reference/request-limits)

---

**기준·시점·가정·출처:** 비용과 API 한도는 2026-08-25에 각 제공자의 공식 공개 페이지에서 확인했으며, 22회 평일 실행·미국 상장 바이오테크 30/100개·원문 전문이 아닌 메타데이터/링크 수집을 가정했습니다. 실제 계약 가격, API 기능, 라이선스 및 호출 한도는 도입 직전에 해당 공식 페이지와 약관을 다시 확인해야 합니다.

**컴플라이언스:** 이 문서는 리서치 시스템과 데이터 운영 설계에 관한 분석이며 개인 맞춤형 금융 자문이 아닙니다.
