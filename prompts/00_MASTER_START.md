# 구현 시작·재개 프롬프트

## 복사해서 사용할 요청

YLL의 현재 작업을 이어서 진행하라. `AGENTS.md`와 `CLAUDE.md`의 구현 계약을 적용하고, `PROJECT_STATUS.md`와 최근 Git 이력에서 완료한 단계·재현 명령·남은 검증을 확인하라. `archive/docs/15_ENGINEERING_BACKLOG.md`에서 현재 요청에 해당하는 미완료 작업 ID를 찾아 의존 순서와 실제 수락 증거를 확인하라.

계약·테스트를 확인할 때 [단계별 수락 기준](../archive/docs/16_ACCEPTANCE_CRITERIA.md)을 사용한다. 실장비가 필요한 작업은 대응하는 합성 fixture와 오프라인 replay 검증부터 진행한다. 단계마다 변경 파일, 실행 명령, 테스트 증거, 미확인 가정, 다음 작업을 `PROJECT_STATUS.md`에 남긴다.

## 구현 순서 01–08

| 단계 | 작업과 확인할 증거 | 기준 문서 |
| --- | --- | --- |
| **01 기반** | 타입·스키마, JSONL 왕복과 잘못된 입력 거부, ROS 없는 mock·fixture 시험 | [데이터 계약](../archive/docs/09_DATA_AND_INTERFACE_CONTRACTS.md) · [테스트 전략](../archive/docs/12_TESTING_AND_SIMULATION.md) |
| **02 기록·재생** | 원본 스캔 해시·취득 시각, 스큐·만료·드롭, 동일 입력의 재생 일치. Pi에서는 원본 토픽과 QoS 확인 | [시간·QoS](../docs/04_ROS2_YOLO_PIPELINE.md) · [Pi 실습](../archive/docs/27_PI_FIELD_PROCEDURES.md) |
| **03 보정·대응** | 내부·외부 보정, 독립 표적 재투영 오차, 프레임·시간 검증. 박스 안 배경 반사 사례 확인 | [보정 계약](../docs/03_SYSTEM_ARCHITECTURE.md#캘리브레이션) · [LiDAR 대응](../docs/05_LIDAR_ASSOCIATION.md) · [투영 알고리즘](../docs/08_ALGORITHMS_PSEUDOCODE.md) |
| **04 영상 검출** | 원본 좌표의 박스·취득 시각·가중치 해시, 독립 데이터의 미탐·오탐 | [YOLO 입력·출력](../docs/04_ROS2_YOLO_PIPELINE.md#yolo26n-영상-인식학습-파이프라인) · [데이터·분할](../archive/docs/10_DATASET_AND_LABELING.md) · [Colab 인계](../docs/11_COLAB_HANDOFF.md) |
| **05 규칙 융합** | 같은 입력으로 B0–B3 비교, 카메라 단독의 미확정 거리와 LiDAR 실측 경고 보존, 불확실·만료 상태 확인 | [대응 상태](../docs/05_LIDAR_ASSOCIATION.md) · [융합 출력 계약](../archive/docs/09_DATA_AND_INTERFACE_CONTRACTS.md) · [고장 시험](../archive/docs/12_TESTING_AND_SIMULATION.md) |
| **06 경량 판단** | B4 특징 순서·결측·모델 계보, 독립 정답과 세션 분할, 검증 데이터의 임계값, 모델 부재 시 규칙 유지 | [학습 특징과 결측](../docs/08_ALGORITHMS_PSEUDOCODE.md#6-학습-특징열-고정) · [데이터 검증](../archive/docs/10_DATASET_AND_LABELING.md) · [합성 학습](../docs/12_SYNTHETIC_EXPERIMENTS.md) |
| **07 정량 평가** | 동일 원본·정답으로 B0–B4의 이벤트 지표와 거리 오류 비교, 취득→출력 지연·드롭·환경에서의 한계 기록 | [평가 프로토콜](../archive/docs/11_EVALUATION_PLAN.md) · [성능 측정](../docs/06_PERFORMANCE_DEPLOYMENT.md) |
| **08 시연·인수** | G0–G3 근거, 새 작업 복사본에서의 재현, 실패 사례·보고서·공개 범위 확인 | [수락 기준](../archive/docs/16_ACCEPTANCE_CRITERIA.md) · [보고서](../docs/10_FINAL_REPORT_TEMPLATE.md) · [안전·라이선스](../docs/07_RISKS_SAFETY_LICENSE.md) |
