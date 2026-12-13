# 11. Colab 작업과 저장소 인계 규칙

소형 AI 모델 개발에는 Google Colab의 **T4·A100·G4 런타임**을 번갈아 사용했다. 실행 기록에는 해당 세션에 배정된 장치를 남긴다.

## 실행할 노트북

| 목적 | 노트북과 실행 요점 |
| --- | --- |
| Open Images 14만 장 준비 | [데이터 준비](../notebooks/YLL_colab_openimages_140k_dataset.ipynb)를 CPU 런타임에서 실행한다. 학습 119,000장·검증 21,000장의 ZIP은 Drive의 `YLL/datasets/yll_140k.zip`에, 진행 기록은 `YLL/datasets/yll_140k_work/`에 둔다. 원본 확보 전에 용량을 확인한다. [원본 다운로드](https://storage.googleapis.com/openimages/web/download_v7.html) |
| YOLO26n 100 Epoch 본학습 | [본학습·재개](../notebooks/YLL_colab_yolo26n_140k_finetune.ipynb)를 GPU에서 실행한다. ①의 `DATASET_ZIP`과 원본 가중치 SHA-256을 확인한다. 기본 산출물은 `YLL/runs/yolo26n_oi_obstacles_140k_ft_v1/` 아래에 저장된다. |
| 물체 클래스·표면 추가학습 | [현장 인식](../notebooks/YLL_colab_yolo26n_scene_finetune.ipynb)의 `detect`는 Epoch 100 `last.pt`에서 COCO 16종 박스를 학습하고, `semantic`은 ADE20K·COCO-Stuff 픽셀 마스크로 벽·바닥·도로·보도·기타를 학습한다. 작업마다 학습 50,000장·검증 2,000장을 사용한다. |

### 중단과 재개

- **본학습**은 같은 ZIP·`RUN_NAME`·`EPOCHS`로 ①부터 실행한다. 완료한 마지막 epoch 다음부터 재개하며, `last.pt`가 손상된 경우 읽을 수 있는 주기 체크포인트를 확인한다. 계획 정지는 `PAUSE_AFTER_EPOCH`에 전체 일정 기준 번호를 넣는다. 새 세션에서는 이 값을 `None` 또는 더 큰 번호로 바꾼다.
- **추가학습**은 CPU 런타임에서 원본 ZIP을 읽어 `ACTION = "prepare"`로 각 작업의 Drive 묶음을 완성한다. 새 GPU 런타임은 완료 묶음을 로컬 디스크에 복원한다. 준비를 중단했다면 같은 설정으로 `prepare`를 다시 실행하고, 학습을 중단했다면 같은 데이터·설정·`RUN_ID`로 `resume`을 선택한다. 완료한 실행은 `evaluate`로 다시 평가한다. 장수를 바꿀 때는 두 데이터 계획을 다시 준비하고 새 `RUN_ID`로 시작한다.
- **실행 상태**는 ②에서 필수 ZIP 경로, ⑥에서 데이터 준비·복원, ⑧에서 학습 시작으로 확인한다. ③–⑤는 함수 등록 단계다. 새 계획을 만들 때 ②에 누락 파일과 다운로드 주소가 함께 나온다. 원본 ZIP을 다른 Drive 폴더에 뒀다면 ①의 `SOURCE_ZIP_DIR`을 지정한다.

## 검증과 인계

- 직접 녹화한 데이터는 같은 실물이나 촬영 세션이 학습·검증·시험에 걸치지 않도록 나눈다. 시험 결과를 본 뒤 바꾼 설정은 새 보류 세트에서 평가한다. 검출을 융합에 전달할 때는 `yll.vision.frame_from_arrays`로 원본 좌표·촬영 시각을 보존하고, 촬영 시각이 없는 공개 이미지는 학습·시각화에 사용한다.
- 실행 식별자·커밋·가중치 SHA-256·모델 클래스·데이터 분할·전처리·임계값·버전·장치와 함께 `results.csv` 및 manifest를 남긴다. 추가학습 기록은 Drive의 `YLL/runs/scene_v2/` 아래 `experiment.json`, `data_manifest.json`, `evaluation.json`에 있다. 데이터 계획과 준비 묶음은 `YLL/datasets/scene_v2_50k/`에 둔다. 검증된 소형 요약은 `results/summaries/colab/`에 보관한다.
- 320px NCNN을 내보내면 `export_manifest.json`으로 파일별 해시를 확인한다. Pi 대시보드에서 검출과 의미 분할 가중치를 함께 지정하면 검출 박스와 표면 마스크를 표시한다. 연산 속도와 검출 성능은 같은 입력 설정으로 Pi에서 별도로 비교한다. [Pi 구동과 AI 전환](13_PI_WEEKEND_RUNBOOK.md#ai-전환-확인) · [Pi 벤치마크](06_PERFORMANCE_DEPLOYMENT.md#pi-4b-벤치마크)
- 가중치와 촬영 원본은 제한된 Drive에 두고 경로와 해시를 인계한다. 비밀값과 개인정보가 담긴 셀 출력은 공유 전에 지운다. [실험 안전과 데이터 보호](07_RISKS_SAFETY_LICENSE.md)

이전 실행은 [장애물 학습 실행본](../notebooks/YLL_colab_train_obstacles.ipynb), [보관 노트북](../archive/notebooks/), [복구 인계 기록](../results/summaries/colab/recovery_20261126T155859Z_0014d08c/)에서 찾을 수 있다.

## 현장 인식 추가학습 결과

2026-12-09에 두 실행의 `results.csv`와 최종 `last.pt`를 Colab에서 확인했다. 두 실행 모두 Tesla T4에서 학습 50,000장·공개 검증 2,000장으로 20/20 epoch를 마쳤다. 아래 값은 각 실행의 공개 검증 세트에서 얻었다. 512px·320px 열은 별도로 불러온 PyTorch `best.pt`의 평가 결과다.

| 실행 | 지표 | 마지막 epoch | `best.pt` 512px | `best.pt` 320px |
| --- | --- | ---: | ---: | ---: |
| `detect_train50k01` | mAP50 / mAP50–95 | 0.4734 / 0.3234 | 0.4740 / 0.3240 | 0.3867 / 0.2617 |
| `semantic_train50k01` | mIoU / 픽셀 정확도 | 0.6614 / 0.8906 | 0.6630 / 0.8908 | 0.6300 / 0.8784 |

각 `best.pt`의 SHA-256이 평가 및 내보내기 기록과 일치했다. 기존 Colab ⑨의 320px FP32 NCNN 변환본 두 개를 재사용했고, 모델마다 4개 파일의 SHA-256을 Colab과 Windows에서 확인했다. Drive의 `YLL/runs/scene_v2/yll_scene_v2_ncnn320_fdc27169_cf5d361e.zip`을 Windows 프로젝트의 `weights/scene_v2_train50k01/`에 풀었다. ZIP의 SHA-256은 `37f30ba21641f86eb9ca89205fb421c4c474dfe589014988d0676686687351ee`이다. [Pi 비교 절차](13_PI_WEEKEND_RUNBOOK.md#같은-프레임에서-두-검출기-비교)
