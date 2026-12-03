# 10. 학습 데이터 수집·주석·세션 분할

## 데이터의 두 층

1. **YOLO 학습용**: 이미지와 객체 분류/위치 정답. 외부 공개 영상은 적절한 사용권·촬영조건 확인 후 사용.
2. **융합 학습/평가용**: 시간 동기화된 영상·LiDAR 스캔, 센서 보정값, 실제 물체의 크기·높이·거리, 위험/비위험 이벤트 라벨. **YOLO 학습 이미지 자체만으로는 센서 융합을 평가할 수 없다.**

## 추천 표적

- 낮은 박스·책·작은 블록 등 쉽게 반복할 수 있는 실제 물체(재질/반사율 기록).
- LiDAR 스캔 평면을 가로지르는 중간 높이 물체.
- 로봇 높이 내에 들어오는 매달린·돌출 장애물(안전하게 고정).
- 충분히 높아 통과 가능한 가로 구조물(**충돌하지 않는 음성 사례**).
- 그림자·포스터·평면 그림·색 무늬·그림자를 이용한 영상 오탐 사례.
- 벽 뒤 거리 반사가 박스 안에 들어오는 배경 교란 장면.

## 각 장면마다 기록할 메타데이터

```text
session_id, scene_id, recording_start_utc,
operator, device_id, camera_model, resolution, exposure,
laser_mount_height_m, camera_mount_height_m, pitch_deg,
calibration_id, transform_hash, rosbag_path,
object_physical_id, object_class, object_height_m, object_width_m,
object_ground_contact_bool, object_true_distance_m,
robot_collision_envelope_m, scenario_label,
lighting_condition, surface_material, reflectivity_note,
test_or_train_split, annotation_version, annotator_id
```

- `object_true_distance_m`는 줄자·별도 교정 장비 등을 통한 **독립적인 현장 계측**. LiDAR가 놓친 객체의 정답을 LiDAR 거리로 만들지 않는다.
- `ground_truth_hazard`는 **시험 로봇의 점유 체적과 실제 충돌이 예상되는가**를 기준으로 정의하며 객체의 이름/높이만 보고 라벨링하지 않는다.
- `blind_spot_type`: `below_plane`, `above_plane`, `intersects_plane`, `other_missing`, `unknown`. 높이 기준은 **실제 LiDAR 관측 단면**을 시험해 판단한다.

## 권장 수집량(계획값, 필수 수량 아님)

- 실험 시나리오 6종 × 3개 거리 × 2개 조명 × 5회 = 180회 *short recordings*은 확대 목표.
- MVP는 가능한 조건부터 **장면 다양성/독립적인 세션 우선**으로 모집. 데이터가 부족할 땐 반복 프레임을 늘리기보다 다양한 객체·거리·배경 확보.
- 센서 전원 재시작, 서로 다른 촬영 시간/위치, 별도의 실물 표적 등 독립 세션을 만들 것.
- 세션당 적어도 몇 초간 카메라·LiDAR 동시 수집하고, 시작/종료·객체 등장 시간을 주석.

## 학습·검증·시험 분할

- **분할 단위는 session_id/scene_id/physical_object_id 단위**. 동일 장면의 프레임을 train/test로 임의 섞지 않음.
- 예시 split 60/20/20이지만 **세션 수와 다양성**이 부족하면 group k-fold를 우선 검토.
- YOLO 학습에 포함된 실물/배경이 융합 시험에도 과도하게 노출되지 않도록 그룹 겹침 확인.
- 세션별 산출물이 모델 가중치 또는 threshold 선택에 쓰였다면 해당 세션은 blind test가 아님.
- 실험 조건별 결과와 전체 micro/macro 평균을 모두 보고.

## 어노테이션 레이어

1. `VisionGT`: 영상에서 실제 보이는 객체 bounding box 또는 mask.
2. `ObjectGT`: 실물 높이/거리/충돌 가능성/스캔 평면 교차.
3. `EventGT`: 특정 물체의 장면 진입·첫 발견 가능 시점·알림 허용 윈도우.
4. `AssociationGT`: 특정 LiDAR 군집이 **어느 실제 표면을 측정했는가**. 대응 없으면 NONE.
5. `FailureGT`: 센서 장애·측정 누락 이유를 확정 가능할 때만; 원인 불명이면 UNKNOWN.

## 데이터 검증 규칙

- 필수 참조: `session_id` ↔ raw rosbag ↔ camera frames ↔ annotation JSONL 일치.
- 모든 주석 파일은 변경 이력과 작성자, QA 상태 저장.
- 라벨 충돌은 독립 재검토 후 확정; 모델 예측을 GT로 그대로 복사 금지.
- 파일 해시(SHA256), 원본 보존, 공개·배포 시 개인정보 비식별 및 라이선스 확인.
- 동기화 기록이 불확실하면 융합 시험에 무조건 포함하지 않고 품질 플래그 표시.

## YOLO 학습 데이터 확보 방법 (2026-11-24 조사)

**결론:** 일반 사람·장애물 데이터셋만으로는 부족하다. 공개 데이터는 **보조**이고, 핵심은 **실제 리그로 직접 찍은 이미지**다. YOLO는 정확한 분류기가 아니라 레이저 평면 밖 장애물을 놓치지 않는 **후보 검출기**다(오탐은 융합·경량 판단이 거른다). 융합 학습·평가용 데이터(위 "데이터의 두 층"의 2번)는 공개 데이터로 대체할 수 없다. 단일 평면 2D LiDAR + 카메라 공개 데이터셋은 찾지 못했다.

일반 데이터셋만으로 부족한 이유:
- 로컬 `weights/yolo26n.pt`(COCO 80 클래스)에는 person·chair·suitcase·backpack·book·bench 등은 있지만 **box·stairs가 없다**(2026-11-24 확인). 실험의 중심 표적인 낮은 상자를 학습한 적이 없다.
- 공개 사진은 대부분 사람 눈높이다. 이 리그는 로봇 높이에서 바닥 쪽을 본다.
- 레이저 평면 아래(상자·책·신발·케이블·문턱)와 위(테이블 상판·선반·매달린 물체) 장면이 일반 데이터셋에는 드물다.

### 권장 순서

| 순서 | 데이터 | 확보 방법 | 비고 |
|---|---|---|---|
| ① | 사전학습 모델 진단 | 실제 리그로 20~30개 장면을 찍어 로컬 `weights/yolo26n.pt`로 미탐·오탐 기록 | 학습 범위의 근거 (docs/06) |
| ② | **직접 촬영 이미지 (핵심)** | 최종 카메라·장착 높이로 표적 촬영 → 0.5~1초 간격 프레임 추출 → CVAT/Label Studio/Roboflow Annotate로 YOLO 형식 라벨 | 장애물 없는 배경 이미지 0~10% 포함(오탐 감소). 사람이 나온 영상은 외부 서비스에 올리기 전 비식별·동의 확인(docs/14) |
| ③ | Open Images V7 일부 | FiftyOne으로 필요한 클래스만, 클래스당 수백~수천 장 | 확인한 클래스: Box, Stairs, Toy, Footwear, Chair, Table, Stool, Shelf, Bookcase, Cabinetry, Waste container, Cart, Ladder, Person, Suitcase, Backpack, Book, Door |
| ④ | COCO | 이미 사전학습에 사용됨 | person·chair 등은 ①로 확인 후 추가 불필요할 수 있음 |
| ⑤ | Roboflow Universe 실내·로봇청소기 데이터 | 페이지에서 YOLO 형식 내보내기 | 예: MYDATA_ROBOTVACUUM(케이블·양말, 32장). 품질·라이선스 데이터셋별 확인 |

③은 `python -m yll.datasets.openimages --config configs/datasets/openimages_obstacles.yaml --out <폴더> [--dry-run]`으로 실행한다(묶음·그림 속 주석 이미지 제외, 배경 5%, ID 해시 분할, manifest·SHA256 기록). [이전 Colab 소규모 학습 노트북](../archive/notebooks/YLL_colab_train_obstacles.ipynb)에서 이 명령을 사용했다. 2026-11-24 validation 분할만으로 dry-run한 결과 장애물 이미지 3,323장(박스 obstacle 6,611·person 2,105)이 나왔다. 기본 설정(validation + test, 클래스당 최대 400장)은 이미지 7,169장(장애물 6,811 + 배경 358, 학습 6,058 / 검증 1,111), 박스 obstacle 15,467·person 3,257개, 약 2.2 GB(추정)다. 원본 클래스 중 Box는 244장뿐이어서 낮은 상자 표본을 늘리려면 `train` 분할을 추가한다(주석 CSV 2.26 GB, Colab 디스크에만 저장). 학습 클래스는 2클래스로 확정했다(ADR-012). 현재 14만 장은 [데이터 생성 노트북](../notebooks/YLL_colab_openimages_140k_dataset.ipynb)에서 공식 `train` 분할로 구성한다.

③~⑤를 섞었으면 직접 촬영 데이터만으로 만든 동일한 독립 시험 세트에서 원본 가중치와 미세 조정 가중치를 비교한다. 성능이 오르지 않으면 섞지 않는다. 학습마다 seed, epoch, optimizer, batch, imgsz, 클래스 매핑을 기록한다. YOLO 학습에 이미 쓴 영상으로 학습형 융합을 독립 평가하지 않도록 위 세션 분할 규칙을 적용한다.

### 클래스 제안 (결정 필요)

공개 이미지 사전학습의 클래스는 `obstacle`, `person`이다. 현장 데이터에서 별도 클래스가 필요하면 `obstacle_low`(바닥의 낮은 물체), `obstacle`(그 밖의 바닥 장애물), `obstacle_overhang`(바닥에 닿지 않고 위에 있는 물체), `person`을 검토한다. 실제 높이는 ObjectGT에 실측값으로 기록한다. ①의 진단 결과로 클래스 변경을 결정하면 [ADR](19_ADR_AND_CHANGELOG.md)에 남긴다.

### 양·라이선스·용량

- Ultralytics 권장치는 클래스당 이미지 1,500장 이상, 라벨 10,000개 이상이다(YOLOv5 문서 기준). 2인·2주에는 어렵다. **직접 촬영 클래스당 수백 장 + 공개 데이터 보충**을 목표로 하고, 한계를 보고서에 적는다.
- Open Images: 라벨 CC BY 4.0, 이미지 CC BY 2.0. 전체는 수백 GB라 필요한 클래스만 받는다. Objects365(학습 이미지 약 174만 장)는 데이터셋 약관을 확인하지 못했다. Ultralytics YAML의 AGPL은 코드에만 해당한다. Roboflow는 데이터셋마다 다르다.
- 수 GB 이상 다운로드는 사용자 확인 후 진행한다(AGENTS 불변식 9). 데이터는 git에 올리지 않고(`/data/`), 출처·버전·라이선스·SHA256과 클래스 매핑표(예: Open Images `Box` → `obstacle_low`)를 manifest로 남긴다.
- KITTI(카메라 + 3D LiDAR)는 투영 검증 참고용일 뿐 C1 단일 평면 데이터와 다르다. RoadObstacle21 등 도로 데이터는 장면이 달라 미지 객체 평가 참고용으로만 본다.

출처: [Open Images V7](https://docs.ultralytics.com/datasets/detect/open-images-v7), [FiftyOne 로더](https://docs.voxel51.com/dataset_zoo/datasets/open_images_v7.html), [Open Images 라이선스](https://www.github.com/openimages/dataset/blob/main/READMEV2.md), [Objects365](https://docs.ultralytics.com/datasets/detect/objects365), [Ultralytics 학습 팁](https://docs.ultralytics.com/yolov5/tutorials/tips_for_best_training_results), [MYDATA_ROBOTVACUUM](https://universe.roboflow.com/nurbanu/mydata_robotvacuum), [Mendeley 실내 로봇 데이터](https://data.mendeley.com/datasets/nnph98d3kc), [YOLIC](https://arxiv.org/pdf/2307.06689), [얇은 장애물](https://arxiv.org/pdf/1708.04006).
