# 24. Colab 작업과 저장소 인계 규칙

YOLO26n 추론·학습과 LiDAR 연동 실험의 일부는 Google Colab에서, Claude/Codex가 아닌 사람이 직접 진행할 수 있다.
이 문서는 Colab 작업이 저장소 계약을 깨지 않고 다시 돌아오게 하는 규칙이다.

- 추론·LiDAR 실험 노트북: [`notebooks/YLL_colab_yolo26n_lidar.ipynb`](../notebooks/YLL_colab_yolo26n_lidar.ipynb) — [Colab에서 열기](https://colab.research.google.com/github/Protocol314/YLL/blob/main/notebooks/YLL_colab_yolo26n_lidar.ipynb)
- 합성 융합 판단 모델 노트북: [`notebooks/YLL_colab_synthetic_fusion_train.ipynb`](../notebooks/YLL_colab_synthetic_fusion_train.ipynb) — [Colab에서 열기](https://colab.research.google.com/github/Protocol314/YLL/blob/main/notebooks/YLL_colab_synthetic_fusion_train.ipynb). 실행·한계는 [docs/24](24_SYNTHETIC_FUSION_TRAINING.md).
- **학습 노트북**: [`notebooks/YLL_colab_train_obstacles.ipynb`](../notebooks/YLL_colab_train_obstacles.ipynb) — [Colab에서 열기](https://colab.research.google.com/github/Protocol314/YLL/blob/main/notebooks/YLL_colab_train_obstacles.ipynb). Open Images 일부로 YOLO26n 장애물 검출기를 사전학습하고(데이터셋은 Drive zip 캐시, 끊기면 이어서 학습), Pi용 NCNN/ONNX와 `training_manifest.json`을 만든다. 장비가 오면 `CUSTOM_DATA_YAML`·`BASE_WEIGHTS`로 직접 촬영 데이터 2단계 학습.
  - 이전 개정판은 로컬 검증(2026-11-24: validation 분할, 클래스당 2장, 1 epoch, imgsz 160)에 이어 사용자가 Colab에서 실제 96 epoch 학습·평가·변환을 수행했다. 증거는 [복구 인계 기록](../results/summaries/colab/recovery_20261126T155859Z_0014d08c/handoff_recovery.json)과 `args.yaml`, `results.csv`, `evaluation_manifest.json`, `export_manifest.json`이다. 재시작 뒤 평가 데이터와 원래 학습 데이터의 동일성은 독립 확인 전이다.
  - 2026-11-26 변경: 캐시 설정과 학습 실행의 기록된 지문을 확인한다. 수정 후 노트북 전체와 Colab 실행은 미검증이며, 새 `yll.colab_guard` 모듈이 같은 저장소 개정판에 있어야 한다.
  - 이미 진행 중인 이전 노트북 실행은 그대로 유지하고 로그·가중치를 보존한다. 새 노트북은 식별 기록이 없는 기존 `RUN_NAME`의 재개를 차단한다. 새 실행에는 새 이름을 사용한다. 사용자 지정 `data.yaml` 해시만으로 이미지·라벨의 변경이나 세션 분할 누수를 확인할 수 없다.

## 0. 노트북별 검증 상태 (2026-11-27 인계 기준)

- **추론·LiDAR 실험 노트북**: 2026-11-24 로컬에서 `tools/check_colab_notebook.py`로 코드 셀 10개를 순서대로 실행했다(Windows, Python 3.12.13, torch 2.14.1+cu126). 셀 ③의 `pip install -e <repo>[dev]`도 별도 가상환경에서 확인했다. 이 노트북의 실제 Colab 런타임과 선택적 파인튜닝 셀(`RUN_TRAIN=True`)은 미검증이다.
- **장애물 학습 노트북**: 이전 개정판으로 사용자가 Colab 학습 후 별도 평가 및 변환을 수행했다. 이후 캐시·실행 식별 보호가 추가된 최신 노트북 전체의 Colab 장시간 실행은 별도 검증하지 않았다.
- **합성 융합 판단 모델 노트북**: 로컬 코드 셀 경로는 테스트했으나 실제 Colab 런타임 실행은 미검증이다. 실제 YOLO 가중치와 도식 RGB·합성 LiDAR를 결합하는 실험은 별도 PC 경로([docs/25](25_YOLO_SYNTHETIC_EXPERIMENT.md), [docs/26](26_SYNTHETIC_MISS_AND_DIVERSITY.md))다.
- 셀 ③에서 `pyproject.toml ... not found`가 나면 clone 경로와 커밋을 확인한다. 기존 폴더를 지우거나 덮어쓰지 말고 필요한 경우 `REPO_DIR`을 별도의 새 경로로 바꾼다.
- 노트북을 고친 뒤에는 위 도구를 다시 돌린다.

## 1. Colab으로 가져가는 것

| 항목 | 위치 |
|---|---|
| 코드·계약 | GitHub `Protocol314/YLL` (노트북이 clone) |
| 촬영 세션 | Drive `YLL/sessions/<SESSION_ID>/frames.csv` + `images/` |
| 학습 데이터셋 | Drive `YLL/datasets/<name>/data.yaml` (Ultralytics 형식) |

`frames.csv` 열: `frame_id,image_path,stamp_ns,time_domain`. `stamp_ns`는 **촬영 시각(정수 ns)**이다.
촬영 시각이 없는 이미지(인터넷·공개 데이터셋)는 미리보기와 YOLO 학습에만 쓰고, 융합용 계약 JSONL은 만들지 않는다.

## 2. Colab에서 지킬 것

1. 검출 결과는 `yll.vision.frame_from_arrays`로만 계약 형식(`VisionDetectionFrame`)으로 바꾼다. bbox는 원본 영상 좌표다.
1-1. 예측은 `rect=False`(정사각형 letterbox)로 한다. 보드에 올리는 고정 크기 NCNN/ONNX 모델과 같은 입력이어야 결과가 일치한다(ADR-011).
2. 신뢰도 임계값 기본값은 `configs/fusion.yaml`의 `vision.min_confidence`다. 바꾸면 manifest에 남긴다.
3. train/val/test는 세션·실물 단위로 나눈다. 노트북의 누수 assert를 끄지 않는다.
4. test split 결과를 본 뒤 임계값·하이퍼파라미터를 바꾸지 않는다(바꿨다면 그 test는 더 이상 blind test가 아니다).
5. Colab GPU 처리 시간(`colab_speed_ms.csv`)은 오프라인 처리 시간이다. 로봇 실시간 지연으로 보고하지 않는다.
6. 가중치·촬영 원본·개인정보는 git에 커밋하지 않는다. Drive 경로와 SHA256만 공유한다.
7. 비밀값(토큰)은 Colab Secrets에만 둔다. 노트북 출력에 남기지 않는다.

## 3. 저장소로 돌려보내는 것

| 산출물 | 형식 | 저장소 처리 |
|---|---|---|
| `handoff_manifest.json` | 추론·LiDAR 실험 노트북의 인계 기록 | `results/summaries/colab/<RUN_TAG>/`에 보관 |
| `training_manifest.json` | 장애물 학습 노트북 ⑨의 학습 인계 기록 | 학습 당시 정보가 보존됐을 때만 생성해 같은 경로에 보관 |
| `handoff_recovery.json` 등 | 학습 런타임 재시작 후 별도 평가·변환·원본 학습 로그를 구분한 복구 인계 기록 | [복구 인계 폴더](../results/summaries/colab/recovery_20261126T155859Z_0014d08c/) 참조 |
| `vision_detections.jsonl` | `VisionDetectionFrame` JSONL | 크기가 작으면 `results/summaries/`, 크면 Drive 경로+해시만 |
| 학습 가중치 `best.pt` | Drive | 커밋 금지. manifest의 SHA256으로 식별, 로컬 `weights/`(gitignore)에 복사 |
| 노트북에서 만든 코드 | — | `src/yll/...`로 옮기고 `tests/`에 테스트 추가 후 커밋. 셀에만 남기지 않는다 |
| 노트북 자체를 고친 경우 | `.ipynb` | 출력 셀을 지우고(Edit → Clear all outputs) 커밋 |

## 4. 인계 받은 쪽(Claude/Codex/사람)이 확인할 것

- [ ] manifest의 `env.git_commit`이 저장소 이력에 있는가, 그 뒤 계약(`schemas/`)이 바뀌었는가.
- [ ] `vision_detections.jsonl`을 `yll.io.read_jsonl(..., VisionDetectionFrame)`으로 읽을 수 있는가.
- [ ] 가중치 SHA256이 manifest와 같은가 (`yll.io.sha256_file`).
- [ ] `training.split_sessions`가 융합 평가 시험 세션과 겹치지 않는가 (docs/10 누수 방지).
- [ ] 측정값을 `docs/16`·보고서에 옮길 때 조건(split, GPU, 버전, 세션 수)을 함께 적었는가.
