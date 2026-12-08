# 독립 연구 검토 프롬프트

## 복사 프롬프트

구현에 참여하지 않은 제3자 관점에서 YLL을 검토하라. `AGENTS.md`와 [수락 기준](../archive/docs/16_ACCEPTANCE_CRITERIA.md)에 따라 구현·테스트·실험 로그를 대조하라.

- [고장 주입 사례](../archive/docs/12_TESTING_AND_SIMULATION.md)로 원본·시간·거리 출처와 센서별 독립 관측을 검증하라.
- [데이터 검증](../archive/docs/10_DATASET_AND_LABELING.md)과 [평가 프로토콜](../archive/docs/11_EVALUATION_PLAN.md)에 따라 분할·임계값·지연 구간과 연구 주장에 사용한 증거를 확인하라.
- [안전·공개 범위](../docs/07_RISKS_SAFETY_LICENSE.md)에 따라 원격 API의 장애 영향과 배포 자료를 확인하라.

발견 순서는 심각도가 높은 순으로 하고, 각각 위치, 재현 입력과 명령, 위반 계약, 영향, 수정 방향과 회귀 테스트를 적어라. 확인된 결함과 현장 실측이 필요한 항목을 구분하라.
