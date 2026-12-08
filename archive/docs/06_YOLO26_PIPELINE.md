# 06. YOLO26n 영상 인식·학습 파이프라인

## 기본 모델 선택

- 1차 모델: **Ultralytics YOLO26n Detect (`yolo26n.pt`)**. 작은 크기와 학습·배포 생태계를 기준으로 선택.
- 선택적 세그멘테이션: **`yolo26n-seg.pt`**. 객체별 마스크가 거리 대응 개선에 유의미한지 확인했을 때만 추가.
- 별도의 단안 깊이 모델은 MVP 기본 입력이 아님. 객체 탐지 모델의 bounding box에는 실제 metric depth가 포함되지 않는다.
- 최신 Ultralytics는 NMS-free 헤드를 **옵션**으로 지원. 실제 API 기본값/내보내기 옵션은 고정 버전에서 확인한다.

## 추론 입력 계약

```text
image_id: string (session_id + frame_seq)
frame_stamp_ns: int (capture time, not processing completion)
frame_id: camera_optical_frame
image_width, image_height
image_data: BGR/RGB as explicitly declared
camera_calibration_id
```

## YOLO 출력 계약

```text
detection_id, frame_stamp_ns, class_id, class_name,
confidence, bbox_xyxy_in_original_image,
optional track_id, optional mask_ref,
inference_started_ns, inference_finished_ns,
weights_hash, model_version
```

바운딩박스는 `xyxy` 픽셀 좌표, **원본 촬영 영상 기준**으로 정의. 이미지 letterbox, crop, resize 후 결과의 좌표 되돌림을 단위 시험에서 검증한다.

## 학습 및 검증

현장 표적·클래스·세션 분할은 [데이터셋·라벨링](10_DATASET_AND_LABELING.md), 공개 데이터 준비와 실제 학습은 [Colab 작업·인계](../../docs/11_COLAB_HANDOFF.md), 검출과 장애물 이벤트 평가는 [평가 프로토콜](11_EVALUATION_PLAN.md)을 따른다.

## 초깃값 예시(성능 보장 아님)

저장소 루트에서 로컬 기본 가중치 `weights/yolo26n.pt`와 예제 이미지 `data/bench/bus.jpg`를 준비한 뒤 실행한다. 두 파일은 로컬에 보관한다.

```python
from ultralytics import YOLO

model = YOLO("weights/yolo26n.pt")
results = model.predict(source="data/bench/bus.jpg", imgsz=640, conf=0.20)
# 결과 박스의 원본 좌표, class/conf, 모델 및 캡처 timestamp를 데이터 계약에 매핑.
# 모델 호출이 수행된 시각으로 촬영 시각을 덮어쓰면 안 됨.
```

`0.20`은 예시 설정이다. 실제 임계값은 검증 데이터의 재현율·오탐을 기준으로 정한다.

## 성능/이식성

- RTX 4060에서 실측 `preprocess / inference / postprocess / decode / transfer` 구간의 시간을 따로 측정.
- 내보내기 형식과 검출 일치 확인은 [Pi 배포·벤치마크](../../docs/06_PERFORMANCE_DEPLOYMENT.md)를 따른다.
- 해당 모델과 라이브러리의 라이선스(AGPL-3.0 등)는 `14_RISKS_SAFETY_LICENSE.md` 준수.
