# 21. Colab 작업과 저장소 인계 규칙

YOLO26n 추론·학습과 LiDAR 연동 실험의 일부는 Google Colab에서, Claude/Codex가 아닌 사람이 직접 진행할 수 있다.
이 문서는 Colab 작업이 저장소 계약을 깨지 않고 다시 돌아오게 하는 규칙이다.

- **기존 장애물 학습 실행본**은 [`notebooks/YLL_colab_train_obstacles.ipynb`](../notebooks/YLL_colab_train_obstacles.ipynb)에 있다. Drive 원본의 ⑧ 모델 변환·⑨ 인계 교체 코드와 실행 결과를 보존한 파일이다.

- **14만 장 데이터 준비**는 [`notebooks/YLL_colab_openimages_140k_dataset.ipynb`](../notebooks/YLL_colab_openimages_140k_dataset.ipynb)를 CPU 런타임에서 실행한다. Open Images 공식 `train` 박스 주석을 기존 30개 원본 클래스 매핑으로 변환해 학습 119,000장과 검증 21,000장을 만든다. 대상 클래스의 박스 주석이 없는 배경 후보를 5% 포함한다. 기존 YLL 사전학습에 사용한 Open Images 공식 `validation`·`test` 분할과 이미지 ID가 겹치지 않는다.
  - 다운로드 계획과 완료한 묶음을 `YLL/datasets/yll_140k_work/`에 저장한다. 세션이 끊기면 ①부터 같은 설정으로 다시 실행한다. 장수와 이미지·라벨 쌍을 확인한 최종 ZIP은 `YLL/datasets/yll_140k.zip`에 저장하며, 본학습 노트북 기본 경로와 일치한다.
  - CVDF의 공식 `train` 이미지 평균 크기에서 환산하면 ZIP 약 41 GB, 묶음과 ZIP을 함께 보관하는 동안 Drive 약 82 GB가 필요하다. 실제 사용량은 선택한 이미지에 따라 달라진다. 주석 CSV만 약 2.26 GB다. ZIP에는 Open Images 이미지 ID, 출처 및 라이선스 안내를 기록한다. 사진과 ZIP은 팀의 접근 제한된 Drive에 보관한다. [Open Images 공식 다운로드](https://storage.googleapis.com/openimages/web/download_v7.html) · [CVDF 원본 파일 크기](https://github.com/cvdfoundation/open-images-dataset#download-images-with-bounding-boxes-annotations)

- **14만 장 본학습**은 [`notebooks/YLL_colab_yolo26n_140k_finetune.ipynb`](../notebooks/YLL_colab_yolo26n_140k_finetune.ipynb)를 Colab에 업로드한다. ①에서 Drive에 준비된 데이터 ZIP 경로를 지정한다. 기본값은 기존 `YLL/runs/yolo26n_oi_obstacles_v1/weights/best.pt`이며, 시작 시 원본 가중치의 SHA-256을 확인한다. 본학습은 새 Drive 폴더 `YLL/runs/yolo26n_oi_obstacles_140k_ft_v1/`에 저장한다.
  - 세션이 끊기면 같은 ZIP과 실행 설정으로 ①부터 다시 실행한다. ZIP 해시와 학습·검증 이미지 목록 지문을 실행 기록과 비교하고, `weights/last.pt`에서 끝난 epoch 다음부터 재개한다. `last.pt`가 손상되면 읽을 수 있는 최신 `weights/epoch*.pt`를 사용한다. 학습기는 `save_period=5`로 주기 파일을 보존한다. 같은 이름으로 두 세션을 동시에 실행하지 않는다.
  - `PAUSE_AFTER_EPOCH`에 전체 학습 기준으로 멈출 epoch를 지정하면 저장 직후 일시 정지한다. 재개 세션에서는 이 값을 `None`이나 더 큰 번호로 바꿀 수 있다. 원래 목표 `EPOCHS`는 유지한다. 최종 가중치와 지표는 새 실행 폴더의 `weights/best.pt`와 `results.csv`에서 가져온다.

### 보관 노트북

- [YOLO26n 추론·LiDAR 연동 실험 템플릿](../archive/notebooks/YLL_colab_yolo26n_lidar.ipynb)은 실행 코드 원본을 보관한다. `tools/check_colab_notebook.py`의 기본 검사 대상이다.
- [소규모 장애물 학습](../archive/notebooks/YLL_colab_train_obstacles.ipynb)은 Open Images 일부로 YOLO26n을 사전학습하고 Pi용 NCNN/ONNX와 `training_manifest.json`을 만든다. 직접 촬영 데이터로 2단계 학습을 할 때 `CUSTOM_DATA_YAML`·`BASE_WEIGHTS`를 지정한다.
  - 이전 개정판에서 사용자가 Colab 학습·평가·변환을 수행했다. 원본 Colab 출력에는 학습 6,058장, 검증 1,111장, 손상 0건이 기록돼 있다. 96 epoch에 11,989초가 걸렸고 `best.pt` SHA-256은 [복구 인계 기록](../results/summaries/colab/recovery_20261126T155859Z_0014d08c/handoff_recovery.json)과 일치한다. 재시작 뒤 평가 데이터와 원래 학습 데이터의 동일성은 독립 확인 전이다.
  - 2026-11-26 개정판은 캐시 설정과 실행 지문을 확인한다. 같은 개정판의 `yll.colab_guard`가 필요하다. 식별 기록이 없는 `RUN_NAME`은 새 이름으로 실행해야 하며, 사용자 지정 `data.yaml` 해시만으로 이미지·라벨 변경이나 분할 누수를 확인할 수 없다.
- [합성 융합 판단 모델 학습](../archive/notebooks/YLL_colab_synthetic_fusion_train.ipynb)의 실행 절차와 한계는 [docs/22](22_SYNTHETIC_FUSION_TRAINING.md)에 있다.
- [14만 장 시간 측정](../archive/notebooks/YLL_colab_yolo26n_140k_pilot.ipynb)은 준비한 14만 장 데이터셋으로 2~3 epoch를 시험한다. Ultralytics `8.4.219`를 설치하고 본학습 기본값인 100 epoch의 스케줄을 사용한다. 결과는 Drive `YLL/pilot_runs/`의 `timing_report.json`과 `trial/results.csv`에 저장한다. 이전 7,169장 기록과 같은 처리량·분할 비율을 가정하면 14만 장을 96 epoch 학습하는 데 약 65시간이며, 원본 데이터 확보와 재접속 시간은 별도로 필요하다.

## 0. 노트북별 검증 상태 (2026-11-27 인계 기준)

- **추론·LiDAR 실험 노트북**: 2026-11-24 로컬에서 `tools/check_colab_notebook.py`로 코드 셀 10개를 순서대로 실행했다(Windows, Python 3.12.13, torch 2.14.1+cu126). 셀 ③의 `pip install -e <repo>[dev]`도 별도 가상환경에서 확인했다. 이 노트북의 실제 Colab 런타임과 선택적 파인튜닝 셀(`RUN_TRAIN=True`)은 미검증이다.
- **장애물 학습 노트북**: 이전 개정판으로 사용자가 Colab 학습 후 별도 평가 및 변환을 수행했다. 이후 캐시·실행 식별 보호가 추가된 최신 노트북 전체의 Colab 장시간 실행은 별도 검증하지 않았다.
- **합성 융합 판단 모델 노트북**: 로컬 코드 셀 경로는 테스트했으나 실제 Colab 런타임 실행은 미검증이다. 실제 YOLO 가중치와 도식 RGB·합성 LiDAR를 결합하는 절차는 [PC 합성 실험](23_SYNTHETIC_MISS_AND_DIVERSITY.md)에 있다.
- 셀 ③에서 `pyproject.toml ... not found`가 나면 clone 경로와 커밋을 확인한다. 기존 폴더를 지우거나 덮어쓰지 말고 필요한 경우 `REPO_DIR`을 별도의 새 경로로 바꾼다.
- 노트북을 고친 뒤에는 위 도구를 다시 돌린다.

## 1. Colab으로 가져가는 것

| 항목 | 위치 |
|---|---|
| 코드·계약 | 같은 개정판의 YLL 작업 복사본. 기존 노트북의 저장소 준비 셀은 지정한 복사본을 사용하거나 GitHub `Protocol314/YLL`에서 가져온다 |
| 촬영 세션 | Drive `YLL/sessions/<SESSION_ID>/frames.csv` + `images/` |
| 학습 데이터셋 | Drive `YLL/datasets/<name>/data.yaml` (Ultralytics 형식) |

`frames.csv` 열: `frame_id,image_path,stamp_ns,time_domain`. `stamp_ns`는 **촬영 시각(정수 ns)**이다.
촬영 시각이 없는 이미지(인터넷·공개 데이터셋)는 미리보기와 YOLO 학습에만 쓰고, 융합용 계약 JSONL은 만들지 않는다.

원격 저장소에 접근할 수 없으면 사용하는 노트북과 같은 개정판의 코드·설정을 Colab에 준비하고 저장소 경로 설정을 해당 작업 복사본에 맞춘다. `pyproject.toml`과 `src/yll/`이 있는 디렉터리가 저장소 루트다.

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
- [ ] 측정값을 `docs/15`·보고서에 옮길 때 조건(split, GPU, 버전, 세션 수)을 함께 적었는가.
