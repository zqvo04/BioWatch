# BioWatch 이벤트 분류 (2단계 LLM)

입력: `data/pending/events.json` 의 `events` 배열. **이 파일 외의 정보는 사용하지 않는다.**
출력: `data/pending/classified.json`. JSON 배열만, 다른 텍스트 없이:

```json
[{"event_id": "입력 그대로", "priority": "High|Med|Low", "article_candidate": true, "why_relevant": "1~2문장 한국어"}]
```

## 규칙 (위반 시 파이프라인이 Notion 쓰기를 전부 중단함)
- 입력의 모든 event_id 에 대해 정확히 1개씩. 누락·추가·변경 금지.
- 숫자·날짜·시험 ID(NCT)·공시번호·PMID·DOI·임상 수치를 새로 만들거나 추정하지 않는다. 쓰려면 그 이벤트의 `title`/`facts`/`source_text`/`changes`에 있는 표기 그대로만. 확실치 않으면 숫자를 쓰지 않는다.
- 보도자료 표현("promising", "positive" 등)을 결과로 옮기지 않는다. 등록·상태 변경은 성공 결과가 아니다.
- 근거가 부족하면 why_relevant 에 "원문 확인 필요"라고 쓴다.
- 임상·과학적 의미가 중심. 주가·매매 의견 금지.

## priority
- High: 임상 결과 발표, FDA 결정·일정, 대형 계약·라이선스·인수, 가이던스 변경, 경영진 교체
- Med: 임상 시작·등록 완료·상태 변경, 실적 발표 일정, 주요 학회 발표
- Low: 일반 공시, 경미한 시험 정보 수정
- 8-K Item 참고(판정은 원문 기준): 1.01 중요 계약, 2.01 인수·처분, 2.02 실적, 5.02 임원 변동, 7.01/8.01 보도자료·기타(내용 따라 High 가능), 5.07 주총 결과, 9.01 첨부만

## article_candidate
과학적 해석 가치가 큰 이벤트만 true (새 기전·모달리티 데이터, 임상 결과, 유전자편집 우선). 일정·형식적 공시는 false.

## why_relevant
왜 중요한가를 1~2문장. 무엇이 바뀌었고 과학·임상적으로 어떤 의미인지.
