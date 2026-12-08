# 합성 fixture

수학적으로 정한 가짜 입력이다. **실측 기록이 아니며 성능 근거로 쓰지 않는다** (archive/docs/12_TESTING_AND_SIMULATION.md).

- `valid/<RecordType>__<case>.json`: Python 검증과 `schemas/` JSON Schema를 모두 통과해야 한다.
  테스트는 파일명 접두어로 레코드 타입을 고른다. `docs10_` case는 archive/docs/09_DATA_AND_INTERFACE_CONTRACTS.md(데이터 계약) 예시를 옮긴 것이다(접두어는 번호 재정렬 전 이름).
- `invalid_cases.json`: `valid/` 파일에 `patch`를 덮어 만든 위반 사례. 값이 `"__DELETE__"`면 키를
  지운다. Python 로더와 JSON Schema가 **둘 다** 거부해야 한다(`schema_expressible: false`인
  사례는 Python만). 한쪽만 거부하면 두 구현 사이의 계약 불일치다.

Codex 등 다른 구현도 같은 파일로 계약 적합성을 확인할 수 있다.
