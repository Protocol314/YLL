# 23. 실제 YOLO·합성 LiDAR 실험과 미검출 진단

## 목적과 진단 범위

Colab에서 학습한 YOLO26n으로 도식 RGB를 직접 추론하고, 같은 가상 장면의 단일 평면 LiDAR·보정·시각과 연결하는 개발 시험이다. 사용자 인계 `best.pt` SHA-256은 `304d4f3a824702a398f703d65f02e50853c1ceb46295aa3d46ca3ac2109f2a07`. 센서 관측과 장면 기하는 합성이다. [48장면 v1 연결 시험](../archive/docs/25_YOLO_SYNTHETIC_EXPERIMENT.md)에 초기 설정과 결과를 보존했다.

기존 48개 장면에서 정답 객체가 매칭되지 않은 11개는 모두 물체 높이 0~0.6m인 동일 시나리오에 속했고, 당시 confidence 0.20에서 YOLO 예측이 0개였다. 학습 분할의 7개만 별도 개발 진단에 사용했다([진단 결과](../results/summaries/yolo_synthetic/diagnostics_20261127/miss_v1/result.json)). 정답 박스는 대략 190~210×145~155px로 영상 안에 있었고 극소 객체나 화면 밖 절단 사례는 아니었다.

- 같은 7개 장면을 YOLO confidence 0.001, NMS IoU 0.70으로 다시 추론한 결과, 6개에서 정답 박스와 IoU≥0.5인 후보가 나타났다(점수 0.0011~0.1734). 나머지 하나에는 같은 조건에서도 정답과 매칭된 후보가 없었다. 이는 임계값을 낮춘 **후처리 결과**이며 NMS 전 내부 후보 상태는 확인하지 않았다.
- 물체 위치·크기·배경·정답을 유지하고 물체 전면에 테두리와 가로선만 추가한 개발용 대조에서는 7개 모두 정답과 IoU≥0.5인 후보가 나타났다(점수 0.7923~0.9372). 사례별 원본/무늬 합성 이미지와 로그·진단 스크립트는 [진단 폴더](../results/summaries/yolo_synthetic/diagnostics_20261127/miss_v1/)에 보존한다. 이 스크립트는 출력 경로 옵션이 없고 PNG를 먼저 덮어쓰므로, 재실행하기 전에 **스크립트 내부의 모든 `results/diagnostics/miss_v1` 저장 경로를 새 빈 경로로 수정**해야 한다. 보존된 스크립트 원본은 바꾸지 말고 별도 사본을 수정한다.
- 가상 카메라 높이가 상자 위아래 범위에 들어가 당시 물체의 윗면·아랫면이 보이지 않고 단색 직사각형처럼 표현된다. 작은 표본에서 검출기의 도식 외관 민감성이 관찰됐으나 신경망 내부 인과와 실제 장면 효과는 미확인이다. 임계값을 낮추면 무관한 저점수 후보도 나타나므로 이를 실제 운용 임계값으로 채택하지 않았다.

## 장면 다양화와 분할

기존 직육면체/벽의 동일 기하에서 RGB에 표면 무늬 5종, 배경 무늬 3종과 밝기 변화를 적용하고 물체 거리·너비·좌우 위치 및 합성 광선의 2% 드롭을 변화시켰다. 외관 변화는 실제 재질·조명, 물체 회전, 가림 또는 움직임 시뮬레이션이 아니다. 무늬·색은 위험 라벨에 따라 설정하지 않고, 시각 speckle 난수와 LiDAR 잡음 난수는 도메인을 나눴다. 센서 기하·독립 정답과 `/scan` 불변식은 유지한다.

`configs/yolo_synthetic_diverse.yaml`에 추론 이전부터 외관(텍스처×배경) 12개 계열을 train 7·validation 2·test 3으로 배정했다. 동일 조합·합성 물체 계열과 동일 RGB 바이트가 여러 분할에 들어가지 않게 검사한다. 명시 계열 분할은 설정에 함께 들어있는 비율값보다 우선하며, 각 계열은 동일 6개 높이 시나리오를 포함한다. YOLO의 confidence 0.20과 독립 정답 박스 매칭 IoU 0.50은 사전에 고정했다.

기존 v1의 학습 분할과, 최종 test의 세 조합을 전혀 포함하지 않는 별도 개발용 9계열만 진단·구현 점검에 사용했다. 최종 실행 전 코드·설정 SHA-256과 출력 분할을 [prerun 기록](../results/summaries/yolo_synthetic/diagnostics_20261127/diverse_prerun_20261127.json)에 보존하고 소스 33개를 `results/yolo_synthetic/diverse_source_20261127/`에 복사했다. 기존 v1 소스 33개 역시 기존 audit SHA와 일치시켜 `results/yolo_synthetic/baseline_source_20261127/`에 보존했다. 전체 소스 스냅샷은 로컬 Git 제외 경로에 있다. v1 실행 이후 변경된 소스 두 파일은 v1 결과 폴더의 `source_snapshot/src/yll/`에도 보존했다.

[개발용 설정](../results/summaries/yolo_synthetic/diagnostics_20261127/dev_diverse_config.yaml)과 `dev_diverse/`의 audit·plan·장면·판단 로그는 중간 버전의 구현 점검 기록이며 최종 test 결과가 아니다. audit에 당시 소스 해시가 남아 있지만 중간 실행의 전체 소스 파일을 별도로 보존하지 않아 코드 바이트 복원을 보장하지 않는다.

## 재실행

저장소 루트에서 `weights/colab_yolo26n/best.pt`와 `.[vision]` 환경을 준비한다. 재실행마다 비어 있는 새 출력 경로를 지정한다. 기준 로그는 [v2 실행 기록](../results/summaries/yolo_synthetic/20261127_diverse_v2/)에 있다.

```powershell
.venv\Scripts\python.exe -m yll.yolo_synthetic_experiment --config configs/yolo_synthetic_diverse.yaml --out-dir results/yolo_synthetic/diverse_repro
```

가상 물체와 로봇 점유 체적의 교차를 독립 정답으로 쓰고, YOLO 박스가 합성 정답 박스와 유일하게 대응할 때만 후보에 위험 라벨을 붙인다. 미검출·미매칭은 장면 감사 로그에 남긴다. 로지스틱 회귀와 전처리는 train에서, 점수 임계값은 validation에서 정한다.

`plan.json`은 추론 전에 고정된 설정·장면·분할·RGB 해시를 보존한다. `scenes.jsonl`은 모든 GT와 YOLO 예측·가상 광선 및 물리 후보·미매칭을, `decisions.jsonl`은 유일 매칭 후보의 규칙·모델 점수를 기록한다. `model.json`은 가중치·전처리·특징·임계값·분할을 갖는다. 상세 SHA와 수치는 `audit.json`에 있다. 프로그램이 생성한 합성 장면별 로그는 버전 관리하며, 모델 가중치 `model.json`은 Git 제외 로컬 파일이다.

## 결과 — 도식 합성 시험에 한정

| 분할 | 장면 / GT 객체 | 정답과 유일 매칭 | 정답 미매칭 | 미매칭 위험 객체 | 정답과 미매칭된 예측 |
|---|---:|---:|---:|---:|---:|
| train | 42 | 27 | 15 | 11 | 6 |
| validation | 12 | 9 | 3 | 1 | 5 |
| test | 18 | 9 | 9 | 7 | 4 |

test에서 정답 미매칭 9장면 중 7장면은 YOLO 출력이 없었고, 2장면은 예측이 있었지만 정답과 IoU≥0.5로 연결되지 않았다. 전체 test 예측 중 4개는 정답과 매칭되지 않았으며 자동으로 음성 라벨링하지 않았다. 합성 3계열 중 객체 미매칭은 각각 checker_wall 1/6, horizontal_floor 3/6, speckle_wall 5/6이다.

위 test의 **유일 매칭 후보 9개에만 조건부로** 경량 점수 임계값을 적용하면 위험 5개 중 3개를 위험으로, 2개를 비위험으로 분류했고, 비위험 4개는 모두 비위험으로 분류했다(TP=3, FN=2, TN=4, FP=0). 여기에는 앞서 정답과 연결되지 않은 위험 객체 7개가 빠져 있다. 평가 표본이 작고 감지 선택 편향이 있으므로 전체 시스템 recall이나 실제 안전 성능으로 보고할 수 없다. 기존 규칙은 별도이며 score는 규칙 결정, 센서 거리, status를 바꾸지 않는다. 유일 매칭 45개에 대해 이 불변 조건을 검사했다.

기존 v1과 새 v2는 장면과 분할이 달라 수치만으로 개선을 비교할 수 없다. 새 test는 코드/가상 장면 계열을 미리 고정했지만, 동일 렌더러·기하·높이 조건이 개발에 사용됐고 외부 사전등록이나 실제 현장의 blind test가 아니다. 같은 설정을 PC에서 재실행해 `plan.json`, `scenes.jsonl`, `decisions.jsonl`, `model.json`, `audit.json` 해시가 모두 일치했다. PC Python 3.12.13, Ultralytics 8.4.218, torch 2.14.1+cu126, NumPy 2.5.4, Pillow 13.0.0, CPU 실행에 한정한다. 후속은 독립된 물체·배경 장면과 실제 센서 수집·보정이며 사람/장애물의 실제 성능 및 Raspberry Pi 지연은 미측정이다.
