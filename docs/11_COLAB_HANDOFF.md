# 11. Colab 작업과 저장소 인계 규칙

## 실행할 노트북

| 목적 | 노트북과 실행 요점 |
| --- | --- |
| Open Images 14만 장 준비 | [데이터 준비](../notebooks/YLL_colab_openimages_140k_dataset.ipynb)를 CPU 런타임에서 실행한다. 학습 119,000장·검증 21,000장의 ZIP은 Drive의 `YLL/datasets/yll_140k.zip`에, 진행 기록은 `YLL/datasets/yll_140k_work/`에 둔다. 원본 확보 전에 용량을 확인한다. [원본 다운로드](https://storage.googleapis.com/openimages/web/download_v7.html) |
| YOLO26n 100 Epoch 본학습 | [본학습·재개](../notebooks/YLL_colab_yolo26n_140k_finetune.ipynb)를 GPU에서 실행한다. ①의 `DATASET_ZIP`과 원본 가중치 SHA-256을 확인한다. 기본 산출물은 `YLL/runs/yolo26n_oi_obstacles_140k_ft_v1/` 아래에 저장된다. |
| 물체 클래스·표면 추가학습 | [현장 인식](../notebooks/YLL_colab_yolo26n_scene_finetune.ipynb)에서 `TASK`를 고른다. `detect`는 Epoch 100 `last.pt`에서 COCO 16종 박스로 전이하고, `semantic`은 ADE20K 사전학습 가중치에서 벽·바닥·도로·보도·기타를 학습한다. 지정 ZIP을 준비하고 `ACTION = "prepare"`로 라벨을 확인한 뒤 GPU에서 학습한다. |

### 중단과 재개

- **본학습**은 같은 ZIP·`RUN_NAME`·`EPOCHS`로 ①부터 실행한다. 완료한 마지막 epoch 다음부터 재개하며, `last.pt`가 손상된 경우 읽을 수 있는 주기 체크포인트를 확인한다. 계획 정지는 `PAUSE_AFTER_EPOCH`에 전체 일정 기준 번호를 넣는다. 새 세션에서는 이 값을 `None` 또는 더 큰 번호로 바꾼다.
- **추가학습**은 같은 데이터·설정·`RUN_ID`로 `ACTION = "resume"`을 선택한다. 완료한 실행은 `ACTION = "evaluate"`로 다시 평가한다. 다른 설정은 새 `RUN_ID`를 사용한다. 같은 실행은 Colab 세션 하나에서만 진행한다.

## 검증과 인계

- 직접 녹화한 데이터는 같은 실물이나 촬영 세션이 학습·검증·시험에 걸치지 않도록 나눈다. 시험 결과를 본 뒤 바꾼 설정은 새 보류 세트에서 평가한다. 검출을 융합에 전달할 때는 `yll.vision.frame_from_arrays`로 원본 좌표·촬영 시각을 보존하고, 촬영 시각이 없는 공개 이미지는 학습·시각화에 사용한다.
- 실행 식별자·커밋·가중치 SHA-256·모델 클래스·데이터 분할·전처리·임계값·버전·장치와 함께 `results.csv` 및 manifest를 남긴다. 추가학습 기록은 Drive의 `YLL/runs/scene_v1/` 아래 `experiment.json`, `data_manifest.json`, `evaluation.json`에 있다. 검증된 소형 요약은 `results/summaries/colab/`에 보관한다.
- 320px NCNN을 내보내면 `export_manifest.json`으로 파일별 해시를 확인한다. 연산 속도와 검출 성능은 같은 입력 설정으로 Pi에서 별도로 비교한다. 기존 대시보드는 박스 검출을 처리하며 표면 분할 표시는 별도 연결이 필요하다. [Pi 벤치마크](06_PERFORMANCE_DEPLOYMENT.md#pi-4b-벤치마크)
- 가중치와 촬영 원본은 제한된 Drive에 두고 경로와 해시를 인계한다. 비밀값과 개인정보가 담긴 셀 출력은 공유 전에 지운다. [실험 안전과 데이터 보호](07_RISKS_SAFETY_LICENSE.md)

이전 실행은 [장애물 학습 실행본](../notebooks/YLL_colab_train_obstacles.ipynb), [보관 노트북](../archive/notebooks/), [복구 인계 기록](../results/summaries/colab/recovery_20261126T155859Z_0014d08c/)에서 찾을 수 있다.
