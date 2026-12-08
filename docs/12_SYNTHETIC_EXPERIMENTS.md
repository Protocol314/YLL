# 12. 합성 융합 실험·미검출 진단·대시보드

합성 장면으로 센서 처리, 실제 YOLO26n의 도식 RGB 검출, 규칙·경량 점수, 대시보드 표시를 단계별로 검증한다. 모든 LiDAR·보정·획득 시각은 가상 설정이고, 실제 YOLO를 사용한 단계는 2단계다. 현장 정확도·지연·안전성은 독립 실측으로 평가한다.

## 1단계. 모의 센서와 경량 점수

### 실행

저장소 루트의 Python 환경에서 다음을 실행한다. GPU와 외부 데이터는 필요 없으며, 재실행에는 새 출력 파일명을 쓴다. [실험 설정](../configs/synthetic_training.yaml)

```powershell
.venv\Scripts\python.exe -m yll.synthetic_training --config configs/synthetic_training.yaml --out results/synthetic/model-new.json
```

[보관된 Colab 노트북](../archive/notebooks/YLL_colab_synthetic_fusion_train.ipynb)을 사용할 때는 같은 개정판의 `src/yll`과 표시된 Git 커밋을 확인하고, `/content` 출력은 런타임 종료 전에 보관한다. 이 노트북의 Colab 실행은 미검증이다.

### 처리와 정답

1. 독립 정적 장면에 물체·배경 벽을 놓고 가상 LiDAR 스캔과 모의 영상 박스를 만든다. 스캔 평면 아래의 물체는 뒤쪽 벽이 대신 관측될 수 있다.
2. 원본 스캔을 보존하고 시간·보정 조건을 통과한 광선만 박스와 대응시킨다. 박스와 배경 반사의 겹침은 `AMBIGUOUS`이고, 영상 단독 검출은 `CAMERA_ONLY`로 남겨 거리를 미확정 처리한다. LiDAR 군집은 별도 `LIDAR_ONLY`다.
3. 로봇 점유 체적과 정답 물체의 교차로 위험 정답을 정한다. 영상 박스·신뢰도·LiDAR 대응 후보 통계와 결측 마스크를 특징으로 사용한다. 세션·장면·물체 단위로 분리한 train에서 전처리와 로지스틱 회귀를 학습하고, validation에서 F1 기준 임계값을 정한다.

결과 JSON은 특징 순서, 전처리, 모델 계수, 설정·데이터 해시, 분할, 시드와 임계값을 기록한다. 기본 구성은 네 가지 장면 틀을 반복하므로 모듈 연결과 처리 검증에 사용한다. 모델 점수는 센서 거리, 대응 상태, 규칙 경고에 영향을 주지 않는다.

## 2단계. 실제 YOLO의 합성 장면 검출

### 목적과 진단 범위

Colab 인계 YOLO26n `best.pt`로 합성 RGB를 추론하고 같은 장면의 가상 LiDAR에 연결했다. v1 48장면에서 미매칭 11건은 모두 높이 0–0.6m의 동일 시나리오였고, 당시 confidence 0.20에서 YOLO 출력이 없었다. 그중 학습 분할 7장면만 개발 진단에 사용했다. [v1 실행 기록](../archive/docs/25_YOLO_SYNTHETIC_EXPERIMENT.md)

- confidence를 0.001, NMS IoU를 0.70으로 조정하자 7장면 중 6개에서 정답과 IoU≥0.50인 후처리 후보가 나왔다. 점수 범위는 0.0011–0.1734였다.
- 위치·크기·정답을 고정하고 물체 전면에 테두리와 가로선을 추가하자 7장면 모두 매칭됐다. 점수 범위는 0.7923–0.9372였다. 이 대조는 도식 외관의 민감도 점검이다. 임계값의 현장 변경은 별도 검증이 필요하다. [진단 수치와 이미지](../results/summaries/yolo_synthetic/diagnostics_20261127/miss_v1/)

진단을 재실행할 때는 `diagnose.py` 사본에서 모든 `results/diagnostics/miss_v1` 출력 경로를 새 빈 디렉터리로 바꾼다. 스크립트는 고정 경로에 PNG를 쓴다.

### 장면 다양화와 분할

v2에서는 표면·배경 무늬, 밝기, 물체 거리·크기·좌우 위치, 2%의 모의 광선 드롭을 변화시켰다. 외관 12계열을 train 7·validation 2·test 3으로 사전 분리하고, 각 계열에 6개 높이 시나리오를 적용했다. 동일 외관 조합·물체 계열·RGB 바이트가 분할 간 겹치지 않았음을 확인했다. 추론 confidence 0.20과 정답 매칭 IoU 0.50은 사전 고정했다. [설정](../configs/yolo_synthetic_diverse.yaml) · [실행 전 기록](../results/summaries/yolo_synthetic/diagnostics_20261127/diverse_prerun_20261127.json)

### 재실행

저장소 루트에 `.[vision]` 환경과 `weights/colab_yolo26n/best.pt`를 준비한다. 기록된 원본 SHA-256은 `304d4f3a824702a398f703d65f02e50853c1ceb46295aa3d46ca3ac2109f2a07`이다. 비어 있는 새 출력 디렉터리를 쓴다.

```powershell
.venv\Scripts\python.exe -m yll.yolo_synthetic_experiment --config configs/yolo_synthetic_diverse.yaml --out-dir results/yolo_synthetic/diverse_repro
```

`plan.json`에는 추론 전에 고정한 분할·RGB 해시, `scenes.jsonl`에는 정답·모든 예측·가상 광선·미매칭, `decisions.jsonl`에는 유일 매칭의 규칙과 점수, `audit.json`에는 수치와 해시가 남는다. 로컬 `model.json`에는 계수와 전처리·분할·임계값이 있다. [v2 실행 기록](../results/summaries/yolo_synthetic/20261127_diverse_v2/)

### 결과 — 도식 합성 시험에 한정

| 분할 | 장면·정답 객체 | 유일 매칭 | 정답 미매칭 | 그중 위험 객체 | 정답 미매칭 예측 |
| --- | ---: | ---: | ---: | ---: | ---: |
| train | 42 | 27 | 15 | 11 | 6 |
| validation | 12 | 9 | 3 | 1 | 5 |
| test | 18 | 9 | 9 | 7 | 4 |

test 미매칭 9장면 중 7장면에는 YOLO 출력이 없었고, 2장면은 출력이 정답과 연결되지 않았다. **유일 매칭된 test 후보 9개**에서 경량 점수 결과는 TP 3·FN 2·TN 4·FP 0이다. 이 점수 분모에는 정답 미매칭 위험 객체 7개가 빠져 있다. 전체 유일 매칭 45개에서 점수가 기존 규칙·거리·상태를 바꾸지 않는 것을 확인했다. 같은 PC CPU 환경에서 5개 산출 파일의 재실행 SHA-256이 일치했다. [검증 환경과 해시](../results/summaries/yolo_synthetic/20261127_diverse_v2/audit.json)

## 3단계. 합성 장면 통합 대시보드

### 대시보드 실행

저장소 루트의 `.[dashboard]` 환경에서 실행한다. 기본 로컬 포트는 8765이며 사용 중이면 `--port 8766`으로 바꾼다. 터미널의 `Ctrl+C`로 종료한다.

```powershell
.venv\Scripts\python.exe -m yll.dashboard.server
```

### 데이터와 해석

기본 입력은 v2의 72개 독립 정적 장면이다. 서버는 기록된 RGB·스캔 해시를 확인하고 기존 YOLO 박스와 규칙 결과를 재생한다. GPU와 가중치 없이 읽기 전용으로 동작하며, 기본 주소는 `127.0.0.1`이다. 시각은 `SIM_TIME`이다. [Pi 라이브 화면 절차](../archive/docs/27_PI_FIELD_PROCEDURES.md#5-pc와-휴대폰에서-라이브-화면)

### 각도별 위험

LiDAR 방위를 15°씩 24개 구간으로 나눈다. 0°는 정면이고 양수는 왼쪽이다. 끝 각도는 다음 구간에 속한다. 방위가 확인된 경고는 해당 구간에 표시한다. 별도 경고가 없을 때 유효 반사가 없거나 판단 미확정 객체가 있으면 **관측 미확정**, 유효 반사만 있으면 **유효 반사 있음**으로 표시한다. 광선 수와 최단 거리는 구간의 반사 요약이며, 방위가 미확정인 영상 경고는 별도 집계한다.

| 장면 선택 | 확인할 표시 |
| --- | --- |
| **검증용 · 0.8m 장애물** | YOLO 추론 미실행. 정면 0°~+15°의 경고와 0.80m 반사, 후방 −180°~−165°의 관측 미확정과 유효 광선 0개를 확인한다. |
| **검증용 · 낮은 장애물** | 높이 0.12m 상자가 0.25m 스캔 평면 아래에 놓인다. 모의 카메라 박스에서 영상 단독 경고 1건과 거리·방위 미확정을 확인한다. 정면 4m 배경 벽은 별도 LiDAR 관측이다. |

기록된 기본 72장면에서 영상 경고 60건의 방위는 모두 미확정이며, LiDAR 군집 최단 거리 약 1.70m는 당시 실험 근접 경고 기준 1m 밖이다. 방위가 있는 경고는 0.8m 장면에서 확인한다.

## 해석의 한계와 다음 작업

v1과 v2는 장면·분할이 다르다. v2의 사전 분할도 같은 렌더러·가상 기하를 공유하므로 실제 성능 판단에는 독립 현장 장면·물체와 물리 정답이 필요하다. 합성 시험의 보정은 `SIM_TIME`에서만 쓰며 실제 입력의 출처와 보정 검증은 별도로 확인한다. 실제 보정·동기화·녹화 뒤 사람과 장애물의 정확도 및 Pi 지연을 측정한다. [현장 보정과 녹화](../archive/docs/27_PI_FIELD_PROCEDURES.md#6-캘리브레이션)
