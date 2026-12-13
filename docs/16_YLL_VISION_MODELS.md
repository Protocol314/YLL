# 16. YLL 영상 모델과 가중치 명세

2026-12-09 기준. YLL은 **경량 영상 인식·센서 융합 시스템**이다. YOLO26n 계열의 소형 비전 모델이 RGB 프레임에서 객체 박스와 표면의 픽셀 분류를 각각 산출한다. 센서 융합 경로는 영상 후보와 2D LiDAR 관측을 공간·시간적으로 정렬하고, 기하와 규칙으로 대응을 확인한다. LiDAR 실측 거리와 영상 단독 후보의 거리 미확정 상태를 구분한다. 소형 언어 모델(SLM)은 언어 처리를 수행하는 모델의 분류다. [YLL 시스템 구조](03_SYSTEM_ARCHITECTURE.md) · [LiDAR 대응](05_LIDAR_ASSOCIATION.md)

## 구조와 출력

- **객체 검출(`detect`)**은 경계 상자 좌표·클래스·신뢰도를 출력한다. YOLO26n의 CNN 기반 특징 추출부가 영상 특징을 만들고, 다중 해상도 특징을 검출 헤드에 전달한다. [Ultralytics v8.4.218 검출 구조](https://github.com/ultralytics/ultralytics/blob/v8.4.218/ultralytics/cfg/models/26/yolo26.yaml)
- **의미 분할(`semantic`)**은 YOLO26n-sem의 `SemanticSegment` 헤드를 사용해 픽셀마다 클래스 ID를 부여한다. 표면의 위치를 영상에서 해석할 수 있으며, 실제 거리는 대응이 확인된 LiDAR 관측에서 얻는다. [Ultralytics v8.4.218 분할 구조](https://raw.githubusercontent.com/ultralytics/ultralytics/v8.4.218/ultralytics/cfg/models/26/yolo26-sem.yaml) · [의미 분할 출력](https://docs.ultralytics.com/tasks/semantic/)
- **C2PSA**는 두 YOLO26n 구조의 CNN 특징 추출부에 포함된 부분 자기주의 모듈이다. 영상 특징 사이의 관계를 반영하는 연산으로, 해당 체크포인트의 파라미터 수에 포함된다. [검출 모델 정의](https://github.com/ultralytics/ultralytics/blob/v8.4.218/ultralytics/cfg/models/26/yolo26.yaml) · [분할 모델 정의](https://raw.githubusercontent.com/ultralytics/ultralytics/v8.4.218/ultralytics/cfg/models/26/yolo26-sem.yaml)

## PyTorch 체크포인트

| 구분 | 실행·체크포인트 | 출력 | 전체 파라미터 | `.pt` 파일 크기 |
| --- | --- | --- | ---: | ---: |
| 기준 검출기 | `yolo26n_oi_obstacles_140k_ft_v1/weights/last.pt` · Epoch 100 | 2종 박스 | 2,534,372개 (2.534M) | 5,438,085바이트 |
| 새 검출기 | `detect_train50k01/weights/best.pt` | 16종 박스 | 2,541,176개 (2.541M) | 5.43 MB |
| 표면 분할기 | `semantic_train50k01/weights/best.pt` | 5종 픽셀 마스크 | 1,631,082개 (1.631M) | 3.43 MB |

표의 `M`은 100만 개 단위다. 전체 파라미터는 `sum(p.numel() for p in model.parameters())`로 세는 스칼라 수로, 가중치와 편향 등을 포함한다. 기준 검출기는 로컬 `weights/last.pt`에서 직접 셌고, Conv·BatchNorm 등의 추론용 결합(`model.fuse()`) 이후에는 2,389,978개였다. 새 검출기와 분할기의 전체 개수 및 `.pt` 파일 크기는 **사용자가 Colab에서 원본을 불러 확인한 값**이다. 로컬 인계 폴더에는 두 신규 체크포인트의 NCNN 변환본과 기록이 있으며, `.pt`의 MB 값은 Colab 출력에 표시된 자릿수를 사용했다. 파일 크기는 저장 정밀도·형식·부가 정보에 따라 달라진다. [Colab 인계](11_COLAB_HANDOFF.md#현장-인식-추가학습-결과)

- **새 검출기의 계수 교차 확인**. 기준 체크포인트의 세 해상도와 두 검출 분기에서 분류 출력층 여섯 개가 각각 입력 채널 80개를 받는다. 이 폭을 유지하면 추가 클래스 하나마다 각 출력층에 가중치 80개와 편향 1개가 필요하다. 2종에서 16종으로 바꾼 전체 파라미터 수는 `2,534,372 + 6 × (16 − 2) × 81 = 2,541,176`개다. NCNN 그래프에서도 추론에 남은 분류 출력층 세 개가 각각 80채널에서 16개 출력을 내는 것을 확인했다. 기본 YAML에서 16종 모델을 새로 초기화하면 분류 입력 폭이 64채널이고 전체 2,510,040개이므로, 모델을 식별할 때 클래스 수와 함께 체크포인트 및 헤드 구조를 기록한다.
- **분할기의 계수 교차 확인**. Ultralytics 8.4.218에서 `yolo26n-sem.yaml`을 5종으로 초기화했을 때 전체 파라미터는 1,631,082개로 Colab 출력과 일치했다.

### 클래스 ID

| 모델 | 순서 |
| --- | --- |
| 기준 검출기 | 0 `obstacle`, 1 `person` |
| 새 검출기 | 0 `person`, 1 `bicycle`, 2 `car`, 3 `motorcycle`, 4 `bus`, 5 `truck`, 6 `bench`, 7 `backpack`, 8 `bottle`, 9 `chair`, 10 `potted_plant`, 11 `suitcase`, 12 `dining_table`, 13 `traffic_light`, 14 `stop_sign`, 15 `dog` |
| 표면 분할기 | 0 `other`(기타), 1 `wall`(벽), 2 `floor`(바닥), 3 `road`(도로), 4 `sidewalk`(보도) |

두 검출기는 `person`의 ID가 다르다. 새 검출기의 장애물 후보는 16개 개별 클래스로 출력되므로, 기준 모델의 범용 `obstacle`과 비교할 때는 같은 프레임의 물체 위치와 클래스 이름을 함께 확인한다. [Pi 동일 프레임 비교 절차](13_PI_WEEKEND_RUNBOOK.md#같은-프레임에서-두-검출기-비교)

## 학습 계보와 평가 범위

| 모델 | 학습 데이터 | 학습/검증 | 시작 가중치 | 종료 |
| --- | --- | ---: | --- | ---: |
| 기준 검출기 | Open Images V7 부분집합 | 119,000 / 21,000장 | 앞선 `person/obstacle` 학습본 | 100/100 epoch |
| 새 검출기 | COCO 2017 박스 주석 부분집합 | 50,000 / 2,000장 | 기준 검출기 Epoch 100의 `last.pt` | 20/20 epoch |
| 표면 분할기 | ADE20K·COCO-Stuff 픽셀 주석 부분집합 | 50,000 / 2,000장 | `yolo26n-sem-ade20k.pt` | 20/20 epoch |

새 검출기와 분할기는 별도 학습 실행이다. 두 실행의 Colab 기록에는 Tesla T4, Ultralytics 8.4.218, PyTorch `2.14.1+cu130`, 512px RGB letterbox, 배치 8, 시드 42가 기록되어 있다. 실험의 저장소 기준 커밋은 `de0e40e8e394e58f53fe087bf67bfe16c199cc7f`이다. 새 검출기의 시작 가중치 해시는 기준 `last.pt`와 일치했다. [본학습 노트북](../notebooks/YLL_colab_yolo26n_140k_finetune.ipynb) · [추가학습 노트북](../notebooks/YLL_colab_yolo26n_scene_finetune.ipynb)

| 공개 검증 지표 | 마지막 epoch | 신규 `best.pt` 512px | 신규 `best.pt` 320px |
| --- | ---: | ---: | ---: |
| 검출 mAP50 / mAP50–95 | 0.4734 / 0.3234 | 0.4740 / 0.3240 | 0.3867 / 0.2617 |
| 의미 분할 mIoU / 픽셀 정확도 | 0.6614 / 0.8906 | 0.6630 / 0.8908 | 0.6300 / 0.8784 |

신규 `best.pt` 열은 PyTorch로 실행한 공개 검증 결과다. 마지막 epoch는 학습 로그의 최종 행을 옮겼다. 검출 mAP50·mAP50–95는 박스 IoU 0.50 및 0.50–0.95 구간의 평균 정밀도이고, mIoU는 의미 분할 클래스별 영역 겹침의 평균이다. 기준 모델의 Open Images 검증 mAP50 0.52294, mAP50–95 0.31132는 별도 클래스·데이터셋에서 얻은 값이다. 모델 간 성능 비교에는 동일 장면과 정답이 필요하다. [평가와 인계 기록](11_COLAB_HANDOFF.md#현장-인식-추가학습-결과)

## 320px NCNN 배포 파일

세 모델의 내보내기 기록은 320px FP32다. 새 두 모델의 입력 텐서는 `1 × 3 × 320 × 320`이다. 아래 바이트 수는 Windows 인계 폴더에서 잰 값이며, 폴더 합계는 `model.ncnn.bin`·`model.ncnn.param`·`metadata.yaml`·`model_ncnn.py` 네 파일만 포함한다.

| 모델 | 모델 폴더 | `model.ncnn.bin` | 네 파일 합계 |
| --- | --- | ---: | ---: |
| 기준 검출기 | `weights/yll_140k_epoch100/last_320_ncnn_model/` | 9,585,520바이트 | 9,613,114바이트 |
| 새 검출기 | `weights/scene_v2_train50k01/detect/detect_best_320_ncnn_model/` | 9,599,128바이트 | 9,626,913바이트 |
| 표면 분할기 | `weights/scene_v2_train50k01/semantic/semantic_best_320_ncnn_model/` | 6,207,780바이트 | 6,224,469바이트 |

| 원본 체크포인트 | SHA-256 |
| --- | --- |
| 기준 `last.pt` | `ea2c4fb87e57144c079694f73d816883177bcf4d695b3c051b0533783d2331d0` |
| 검출 `best.pt` | `fdc27169f7ca99786c95bc4a87cdae0375b1a6b37fe6d2e5b90cdabea37601cb` |
| 분할 `best.pt` | `cf5d361ea10d483b681b6be4dc8da31a1597d164e2a404391e997709d8060c0c` |

신규 모델의 `evaluation.json`에 적힌 `best_sha256`이 `export_manifest.json`의 `source_sha256`과 일치하며, NCNN 네 파일의 개별 해시도 로컬에서 원본 기록과 대조했다. 각 작업의 `experiment.json`에는 분할 보고서 해시·시작 가중치·학습 환경이 있다. Drive 원본은 `YLL/runs/scene_v2/<실행명>/`에 있으며, 모델의 기록된 라이선스는 Ultralytics AGPL-3.0이다. [인계 묶음과 재현 절차](11_COLAB_HANDOFF.md) · [데이터 및 모델 라이선스](07_RISKS_SAFETY_LICENSE.md)

두 신규 모델의 320px NCNN을 Pi 4B에 배치했다. 대시보드는 같은 카메라 프레임에 검출 박스와 분할 마스크를 표시한다. AI OFF에서 두 추론의 새 호출이 멈추고 카메라와 LiDAR가 계속 갱신됐다. 현장 정확도와 장시간 부하 측정은 별도 실험에 해당한다. [실행과 시험 기록](../PROJECT_STATUS.md)

## 경량 판단 모델과의 관계

영상 모델과 별도로, 초기 Open Images `person/obstacle` 검출기의 출력과 모의 2D LiDAR를 연결한 합성 실험 v2에서 이진 로지스틱 회귀를 학습했다. 후보마다 클래스 원핫·영상 박스·신뢰도·LiDAR 투영 통계·시간 차를 포함한 13개 특징에 존재 여부 마스크 13개를 붙여 입력으로 쓴다. **학습 계수는 가중치 26개와 편향 1개로 총 27개**다. 시드 216, 학습 200 epoch를 사용했고, 유일 매칭 후보의 학습·검증·시험 분할은 27·9·9개다. 임계값 0.831591은 검증 F1 기준으로 선택했다. [합성 실험 v2](12_SYNTHETIC_EXPERIMENTS.md#2단계-실제-yolo의-합성-장면-검출) · [실험 감사 기록](../results/summaries/yolo_synthetic/20261127_diverse_v2/audit.json)

점수는 합성 위험 정답에 대한 비교 출력이다. 영상·LiDAR 대응 상태와 실측 거리는 기하·규칙으로 결정하며 근거리 물리 장애물 경고를 유지한다. 현장 성능을 판단하려면 독립 촬영 장면과 보정된 LiDAR 관측에서 검증해야 한다. [융합 규칙](05_LIDAR_ASSOCIATION.md)
