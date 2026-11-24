# 24. Colab 작업과 저장소 인계 규칙

YOLO26n 추론·학습과 LiDAR 연동 실험의 일부는 Google Colab에서, Claude/Codex가 아닌 사람이 직접 진행할 수 있다.
이 문서는 Colab 작업이 저장소 계약을 깨지 않고 다시 돌아오게 하는 규칙이다.

- 노트북: [`notebooks/YLL_colab_yolo26n_lidar.ipynb`](../notebooks/YLL_colab_yolo26n_lidar.ipynb)
- Colab에서 열기: <https://colab.research.google.com/github/Protocol314/YLL/blob/main/notebooks/YLL_colab_yolo26n_lidar.ipynb>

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
2. 신뢰도 임계값 기본값은 `configs/fusion.yaml`의 `vision.min_confidence`다. 바꾸면 manifest에 남긴다.
3. train/val/test는 세션·실물 단위로 나눈다. 노트북의 누수 assert를 끄지 않는다.
4. test split 결과를 본 뒤 임계값·하이퍼파라미터를 바꾸지 않는다(바꿨다면 그 test는 더 이상 blind test가 아니다).
5. Colab GPU 처리 시간(`colab_speed_ms.csv`)은 오프라인 처리 시간이다. 로봇 실시간 지연으로 보고하지 않는다.
6. 가중치·촬영 원본·개인정보는 git에 커밋하지 않는다. Drive 경로와 SHA256만 공유한다.
7. 비밀값(토큰)은 Colab Secrets에만 둔다. 노트북 출력에 남기지 않는다.

## 3. 저장소로 돌려보내는 것

| 산출물 | 형식 | 저장소 처리 |
|---|---|---|
| `handoff_manifest.json` | 노트북 ⑦이 생성 | `results/summaries/colab/<RUN_TAG>/`에 커밋 |
| `vision_detections.jsonl` | `VisionDetectionFrame` JSONL | 크기가 작으면 `results/summaries/`, 크면 Drive 경로+해시만 |
| 학습 가중치 `best.pt` | Drive | 커밋 금지. manifest의 SHA256으로 식별, 로컬 `weights/`(gitignore)에 복사 |
| 노트북에서 만든 코드 | — | `src/yll/...`로 옮기고 `tests/`에 테스트 추가 후 커밋. 셀에만 남기지 않는다 |
| 노트북 자체를 고친 경우 | `.ipynb` | 출력 셀을 지우고(Edit → Clear all outputs) 커밋 |

## 4. 인계 받은 쪽(Claude/Codex/사람)이 확인할 것

- [ ] manifest의 `env.git_commit`이 저장소 이력에 있는가, 그 뒤 계약(`schemas/`)이 바뀌었는가.
- [ ] `vision_detections.jsonl`을 `yll.io.read_jsonl(..., VisionDetectionFrame)`으로 읽을 수 있는가.
- [ ] 가중치 SHA256이 manifest와 같은가 (`yll.io.sha256_file`).
- [ ] `training.split_sessions`가 융합 평가 시험 세션과 겹치지 않는가 (docs/11 누수 방지).
- [ ] 측정값을 `docs/17`·보고서에 옮길 때 조건(split, GPU, 버전, 세션 수)을 함께 적었는가.
