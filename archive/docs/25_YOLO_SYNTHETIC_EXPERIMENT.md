# 학습된 YOLO와 합성 LiDAR 연결 시험

> 48장면 v1 실행 기록. 현재 실행·진단 절차는 [합성 실험 v2](../../docs/12_SYNTHETIC_EXPERIMENTS.md#2단계-실제-yolo의-합성-장면-검출)에 있다.

## 목적과 범위

사용자가 Colab에서 학습한 YOLO26n `best.pt`로 직접 렌더링한 도식 이미지를 추론한다. 같은 가상 장면의 직육면체와 벽에서 2D LiDAR 광선을 생성하고, 기하와 시간 게이트를 거친 대응 후보의 특징으로 소형 로지스틱 회귀 위험 점수를 학습한다. RGB·라이다·취득 시각·보정은 모두 **합성**이며 실제 카메라·센서·환경 성능이 아니다. 검출기는 실제 학습된 가중치를 사용하지만, 판단 모델은 이미지에서 직접 학습하는 것이 아니다.

## 실행

프로젝트 루트에서 `weights/colab_yolo26n/best.pt`와 `.[vision]` 환경을 준비한 후 실행한다. 원격 전송·데이터 다운로드는 하지 않는다.

```powershell
.venv\Scripts\python.exe -m yll.yolo_synthetic_experiment --config configs/yolo_synthetic_experiment.yaml --out-dir results/yolo_synthetic/my_run
```

이미 존재하는 출력 폴더는 거부한다. 다른 이름으로 재실행한다. `scenes.jsonl`은 장면별 기하, 가상 시각·원본 광선값·검출·정답·대응 후보·결측 마스크와 분할을 기록한다. `audit.json`은 전체 장면과 미검출·모호 사례를 분할별로 집계하며, 충분한 라벨 예제가 있으면 `model.json`과 `decisions.jsonl`도 출력한다. JSONL의 비유한 광선값은 `NaN`/`+Infinity`/`-Infinity` 문자열로 명시한다.

## 정답과 분할

- 검출에 앞서 고정 seed로 세션·장면·합성 물체 계열별 train/validation/test를 나눈다. 같은 픽셀 바이트가 여러 분할에 나오면 중단한다.
- 물체와 로봇 점유 체적의 교차로 생성한 독립 `is_true_hazard`를 사용한다. 실제 YOLO 박스와 합성 기하 정답 박스가 유일하게 1:1 대응할 때만 그 라벨을 후보 특징에 붙인다. YOLO 미검출·미매칭·모호 사례는 음성 정답으로 둔갑시키지 않고 전체 장면 감사 로그에 남긴다.
- 평균·결측 대체·가중치는 train에서, 점수 임계값은 validation에서 결정한다. test는 점검용으로 보존한다. 개발 과정에서 test를 확인한 반복 실행은 blind test가 아니다.
- 학습 타깃은 위험 여부 1개이며 `is_valid_association`은 미라벨이다. 모델은 거리·융합 상태·기존 물리 경고를 변경하지 않는다. 규칙 및 학습 점수의 비교는 같은 매칭 후보에 한하며 전체 시스템·동일 recall 비교가 아니다.

## 한계

도식 렌더러는 단일 불투명 직육면체·벽·바닥과 정적 장면만 표현한다. 모든 분할이 같은 렌더러와 유사한 색 계열을 공유하므로 이미지 해시와 ID가 달라도 새로운 실제 장면에 대한 독립 일반화 평가가 아니다. 검출에 실패한 객체는 후보별 판단 지표에 들어가지 않으므로 반드시 전체 장면 미검출 집계와 같이 본다. 이 실험은 실제 LiDAR·카메라의 검출률, 실제 calibration, Pi 지연, 실제 융합·안전을 검증하지 않는다. 실제 동시 수집·독립 정답이 준비되면 별도 분할과 검증으로 다시 학습해야 한다.

후속 다양화 설정은 도식 표면·배경 무늬와 밝기를 추가한다. 아래 최초 실행은 그 확장 전의 기본 설정이다. 진단·새 결과는 [합성 실험 v2](../../docs/12_SYNTHETIC_EXPERIMENTS.md#2단계-실제-yolo의-합성-장면-검출)를 참고한다.

의존성은 core와 분리해 함수 실행 시 불러온다. 이번 로컬 환경은 Python 3.12.13, Ultralytics 8.4.218, NumPy 2.5.4, Pillow 13.0.0이며, Python 3.10·ROS·Colab은 이 실험으로 검증하지 않았다. 설치된 Ultralytics 패키지 메타데이터는 NumPy와 Pillow를 의존성으로 포함한다. CPU 실행은 GPU와 같은 환경임을 뜻하지 않는다.

## 최초 연결 실행 (2026-11-27)

명령: `.venv\Scripts\python.exe -m yll.yolo_synthetic_experiment --config configs/yolo_synthetic_experiment.yaml --out-dir results/summaries/yolo_synthetic/20261127_cpu_v1`. 파일별 해시와 조건은 해당 `audit.json`에 기록했다. 장면별 `scenes.jsonl`과 판단 `decisions.jsonl`은 프로그램이 생성한 합성 원본 로그로 버전 관리하며, 경량 모델 가중치를 담은 `model.json`은 로컬에 보관하고 Git에서 제외한다.

최초 실행 당시 소스는 미커밋 상태였으며 이후 다양화 구현으로 두 파일이 바뀌었다. 당시 소스 SHA-256은 `audit.json`에 있고, 현재 소스와 달라진 `synthetic_scene.py`·`yolo_synthetic_experiment.py` 두 파일의 원본은 이 결과 폴더의 `source_snapshot/src/yll/`에 보존한다. 나머지 소스는 이번 커밋의 파일과 최초 audit 해시를 대조해 확인할 수 있다. 기록된 실행 조건과 전체 소스를 사용해야 과거 산출물을 재현할 수 있다.

| 분할 | 생성 장면 | 유일 대응된 검출 | 정답 객체 미검출 |
|---|---:|---:|---:|
| train | 28 | 21 | 7 |
| validation | 8 | 6 | 2 |
| test | 12 | 10 | 2 |

37개 매칭 후보로 로지스틱 회귀를 학습했다. test의 10개 매칭 후보에는 위험 7개·비위험 3개가 있고, 위험 5개와 비위험 3개를 맞췄으며 위험 2개를 놓쳤다. **YOLO 미검출 2개는 이 후보별 혼동표에 포함되지 않는다.** 전체 48개 장면의 미검출 11개는 모두 높이 0~0.6m로 레이저 평면과 교차하는 동일 시나리오 계열에 속한다. 이 도식 환경에서 관찰한 결함일 뿐 실제 현장의 미탐률이 아니다.

검증된 근거리 물리 장애물을 점수가 억제하지 않는다는 기존 규칙을 유지하며, 본 실행에서는 매칭 후보 37개에 점수를 넣어도 상태·결정·거리 관련 보호 필드의 변화가 없음을 검사했다. 개별 근거리 LiDAR-only 불변식은 단위·통합 테스트도 참조한다. 설정을 고정했으나 개발 smoke에서 test 결과가 이미 노출되어 이 결과를 독립 blind test로 취급하지 않는다.

동일 설정으로 `results/yolo_synthetic/repro_20261127/`에 다시 실행해 `scenes.jsonl`, `decisions.jsonl`, `model.json`, `audit.json`의 SHA-256이 첫 실행과 각각 일치했다. 재현 확인은 위 PC·패키지 버전 조건에서만 이루어졌다.
