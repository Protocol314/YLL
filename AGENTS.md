# AGENTS.md — YLL 공통 구현 계약

YLL은 단일 평면 2D LiDAR, RGB 카메라, YOLO26n과 로컬 경량 판단 모델을 쓰는 2인 연구 프로젝트다. 보유한 RPLIDAR C1과 Pi 4B의 ROS 2 Humble을 현장 기준으로 삼는다. 모델 개발에는 Google Colab의 T4·A100·G4 런타임을 사용했다. 문서와 사용자 응답은 한국어로, 코드 이름과 타입은 영어로 작성한다. [연구 범위](docs/01_REQUIREMENTS_SCOPE.md) · [Colab 인계](docs/11_COLAB_HANDOFF.md)

## 필수 불변식

1. `/scan`의 원본 `sensor_msgs/LaserScan`을 보존한다. 파생값과 추정 거리는 별도 출력에 둔다.
2. `CAMERA_ONLY` 탐지는 융합 출력에 남긴다. 검증된 거리 추정기가 없으면 `range_m=null`, `range_source=UNKNOWN`을 유지한다.
3. 영상 박스 안의 LiDAR 배경 반사는 대응 증거를 확인한다. 대응이 불확실하면 `AMBIGUOUS`로 표시한다.
4. 원본 취득 시각과 보정 버전을 보존한다. 취득 시각과 추론 완료 시각은 별도 필드로 기록한다. `LaserScan.header.stamp`는 첫 광선의 시각으로, `time_increment`는 신뢰할 수 있는 경우에 광선별 계산에 사용한다.
5. 학습형 융합 전에 결정적 내부·외부·시간 보정을 수행하고 독립 표적으로 검증한다. 모델에 좌표계 보정 책임을 맡기려면 별도 검증이 필요하다.
6. 명시적이고 테스트할 수 있는 안전 규칙을 충족할 때만 유효한 근거리 물리 장애물 경고를 해제할 수 있다. 실패·시간 초과 시 관측을 미확정 또는 제한 상태로 표시한다.
7. 융합·재생·위험 표시는 로컬 경로로 진행한다. 실시간 영상 처리에는 현재 프레임의 YOLO 추론 결과를 쓴다. 외부 API는 사용자가 허용한 선택적 비동기 비교에 한정한다.
8. 정확도·지연·검증된 임계값을 보고할 때는 원본 로그와 측정 환경을 남긴다. 연구의 3D 복원·안전 검증 성과는 해당 실험 증거를 기준으로 판단한다.
9. 수 GB 데이터셋 다운로드, 유료 API 사용, Pi 작업공간 삭제, 운영 ROS 설정 변경, 모터 제어, 사용자 녹화 전송에는 구체적인 사용자 허용이 필요하다.
10. ROS와 Python, WSL과 Windows 사이의 실행 경계를 명시한다. DDS 발견과 시계 동기화는 해당 환경에서 직접 확인한다.

## 작업 순서와 증거

- [프로젝트 상태](PROJECT_STATUS.md)와 최근 Git 이력을 먼저 읽는다. [구현 시작·재개](prompts/00_MASTER_START.md)의 단계 01–08 및 [백로그](archive/docs/15_ENGINEERING_BACKLOG.md)를 대조해 다음 미완료 작업을 이어간다. Colab 산출물은 [인계 규칙](docs/11_COLAB_HANDOFF.md)을 따른다.
- 스키마는 `src/yll/types.py`를 정본으로 하며 `python -m yll.schema --out schemas`로 생성한다. `schemas/`의 생성 파일은 도구를 통해 갱신한다. [데이터 계약](archive/docs/09_DATA_AND_INTERFACE_CONTRACTS.md)
- 오프라인 재생과 합성 fixture에서 해당 조건을 확인한 뒤 하드웨어를 연동한다. 단계별 변경 파일, 실행 명령, 시험 증거, 미확인 가정과 다음 작업을 남긴다. 객관적 수락 기준을 통과한 항목만 완료로 표시한다. [수락 기준](archive/docs/16_ACCEPTANCE_CRITERIA.md)
- 의존성이나 버전이 불명확하면 설치 환경과 공식 출처를 확인한 뒤 버전·근거를 남긴다. [ADR 및 변경 이력](archive/docs/19_ADR_AND_CHANGELOG.md)

## 구현 관례

- ROS 2 Humble용 Python 3.10 호환성을 유지하고, 비ROS 학습 의존성은 필요에 따라 분리한다. `ruff`, `pytest`, 타입 힌트와 근거가 있는 데이터 타입 라이브러리를 사용한다.
- 핵심 로직을 ROS 없이 시험할 수 있게 구성하고 ROS 노드는 어댑터로 둔다. `yll.mock`의 `MockVision`·`MockLidar`와 `yll.capture.ReplayAdapter`를 재사용한다. 광선 투영, 무효 거리, 시각·좌표 오류, 배경·영상 단독·만료 사례는 [테스트 전략](archive/docs/12_TESTING_AND_SIMULATION.md)의 고장 시험에서 확인한다.
- 설정값과 수치 임계값의 근거는 YAML과 관련 문서에 기록한다. 결정적 시드와 세션 단위 분할을 적용한다.
- 모델 산출물에는 Git 커밋, 분할 ID, 특징 순서, 전처리, 시드, 프레임워크 버전, 임계값과 라이선스를 기록한다.

## 작업 방식

MVP 기본값으로 진행하고 선택 기능은 플래그로 분리한다. 장비나 가중치가 준비되기 전에는 인터페이스·모의 입력·재생으로 검증을 진행하고 실측 항목은 미검증으로 남긴다. 추가 장비 구매는 기존 장비의 측정 결과를 기준으로 판단한다.
