# 26. YOLO 학습 데이터셋 구성과 확보 방법

> 작성: 2026-11-24. 원칙은 docs/11, 학습 절차는 docs/06을 따른다. 이 문서는 "무엇을 어디서 구하는가"를 정한다.
> 아직 데이터를 내려받지 않았다(Open Images 클래스 목록 CSV만 확인).

## 1. 결론

일반 사람·장애물 데이터셋만으로는 부족하다. 공개 데이터셋은 **보조**로 쓰고, 핵심은 **실제 리그로 직접 찍은 데이터**다.
이 연구에서 YOLO는 정확한 물체 분류기가 아니다. 레이저 평면 밖 장애물을 놓치지 않는 **후보 검출기**다.
오탐은 뒤의 융합·경량 판단이 걸러 낸다(docs/08).

## 2. 데이터는 두 층이다 (docs/11)

| 층 | 내용 | 공개 데이터로 대체 |
|---|---|---|
| YOLO 학습용 | 이미지 + 박스 라벨 | 일부 가능 (§4) |
| 융합 학습·평가용 | 카메라 + C1 동시 기록 세션, 줄자로 잰 거리·높이, 위험 이벤트 라벨 | **불가.** 단일 평면 2D LiDAR + 카메라 공개 데이터셋은 찾지 못했다. KITTI 등은 3D LiDAR라서 같은 조건이 아니다 |

연구 결과(사각지대 미탐률, 오경고, 잘못된 거리 대응)는 두 번째 층에서만 나온다.

## 3. 일반 데이터셋만으로 부족한 이유

1. **클래스가 맞지 않는다.** 로컬 `yolo26n.pt`(COCO 80 클래스)를 확인한 결과는 다음과 같다(2026-11-24).
   - 있는 클래스: person, chair, bench, suitcase, backpack, handbag, book, bottle, potted plant, couch, bed, dining table, sports ball, teddy bear 등
   - **없는 클래스: box, stairs.** 실험의 중심 표적인 낮은 상자를 사전학습 모델은 학습한 적이 없다.
2. **시점이 다르다.** 공개 사진은 대부분 사람 눈높이에서 찍었다. 이 리그는 로봇 높이에서 바닥 쪽을 보므로 바닥 물체가 작고 비스듬하게 보인다.
3. **연구 대상이 특수하다.** 레이저 평면 아래 물체(상자·책·신발·케이블·문턱)와 위로 돌출된 물체(테이블 상판·선반·매달린 물체)를 잡아야 한다. 일반 데이터셋에는 이런 장면이 드물다.

## 4. 데이터 구성 (권장 순서)

| 순서 | 데이터 | 확보 방법 | 비고 |
|---|---|---|---|
| ① | 사전학습 모델 진단 | 실제 리그로 20~30개 장면을 찍어 `yolo26n.pt`로 추론하고 미탐·오탐을 기록 | 학습 범위의 근거. 데이터 수집 전 첫 단계 (docs/06 §학습 1) |
| ② | **직접 촬영 이미지 (핵심)** | 실제 카메라·장착 높이로 표적 촬영 → 프레임 추출 → 라벨링 | §5 참고 |
| ③ | Open Images V7 일부 | FiftyOne으로 필요한 클래스만, 클래스당 수백~수천 장 | 박스 라벨 클래스 602개 중 확인한 관련 클래스: Box, Stairs, Toy, Footwear, Chair, Table, Stool, Shelf, Bookcase, Cabinetry, Waste container, Cart, Ladder, Pillow, Person, Suitcase, Backpack, Book, Door, Flowerpot, Plant, Bench, Bicycle, Dog, Cat |
| ④ | COCO | 이미 사전학습에 사용됨 | person·chair 등은 추가 데이터 불필요할 가능성이 큼 (①로 확인) |
| ⑤ | Roboflow Universe 실내·로봇청소기 데이터 | 페이지에서 YOLO 형식으로 내보내기 | 예: MYDATA_ROBOTVACUUM(케이블·양말, 32장). 품질·라이선스는 데이터셋마다 직접 확인 |

공개 데이터는 시점이 다르다. 그래서 ③~⑤를 섞을 때는 **직접 촬영 데이터만으로 만든 시험 세트**에서 성능이 오르는지 확인한다. 오르지 않으면 섞지 않는다.

## 5. 직접 촬영 데이터 만들기

### 클래스 제안 (결정 필요)

물체 이름보다 "무언가 있다"를 놓치지 않는 것이 중요하므로 클래스를 적게 시작한다.

| 클래스 | 뜻 | 예시 표적 |
|---|---|---|
| `obstacle_low` | 바닥에 놓인 낮은 물체 | 상자, 책 더미, 신발, 케이블 뭉치, 문턱 |
| `obstacle` | 그 밖의 바닥 장애물 | 의자, 쓰레기통, 가방 |
| `obstacle_overhang` | 바닥에 닿지 않고 위에 있는 물체 | 테이블 상판, 선반, 매달린 물체 |
| `person` | 사람 | COCO 사전학습 활용 |

- 클래스 이름은 형상 구분일 뿐이다. 높이·거리를 뜻하지 않는다. 실제 높이는 ObjectGT에 줄자로 잰 값을 따로 남긴다(docs/06, docs/11).
- docs/06 초안의 `box_low`, `obstacle_medium`, `unknown_visual`과 이름이 다르다. 클래스를 확정하면 docs/06도 같이 고치고 docs/21에 ADR로 남긴다.

### 촬영·라벨링

1. **촬영:** 최종 리그의 카메라·해상도·장착 높이·각도 그대로 찍는다. 표적마다 거리 3단계 이상, 각도·조명을 바꿔 가며 짧은 영상을 찍는다(docs/11 §권장 수집량).
2. **프레임 추출:** 인접 프레임은 거의 같은 사진이다. 0.5~1초 간격으로 뽑는다.
3. **라벨링 도구:** CVAT, Label Studio, Roboflow Annotate 중 하나를 쓴다. YOLO 형식으로 내보낸다. 사람이 나온 영상은 외부 서비스에 올리기 전에 비식별·동의 여부를 확인한다(docs/15).
4. **배경 이미지:** 장애물이 없는 바닥·복도 이미지를 전체의 0~10% 넣는다. 라벨 파일이 없으면 배경으로 처리되고, 오탐이 줄어든다.
5. **분할:** 세션·실물 단위로 학습/검증/시험을 나눈다. 같은 세션의 프레임을 여러 split에 섞지 않는다(ADR-005). Colab 노트북 ⑥의 누수 검사를 그대로 쓴다.
6. **분리:** YOLO 학습에 쓴 영상을 융합 평가 시험 세션으로 재사용하지 않는다(docs/11).

### 데이터 양

- Ultralytics 권장치는 클래스당 이미지 1,500장 이상, 라벨 10,000개 이상이다(YOLOv5 문서 기준).
- 2인·2주 일정에서는 어렵다. 현실적인 목표는 **직접 촬영 클래스당 수백 장 + 공개 데이터 보충**으로 파인튜닝하는 것이다.
- 데이터가 적다는 한계와 시험 세트 규모를 보고서에 그대로 적는다.

## 6. 공개 데이터 사용 시 주의

| 데이터셋 | 라이선스 | 용량·주의 |
|---|---|---|
| Open Images V7 | 라벨 CC BY 4.0, 이미지 CC BY 2.0 (Flickr 원 저작자 표기) | 전체는 수백 GB. 필요한 클래스만 받는다 |
| COCO | 라벨 CC BY 4.0, 이미지는 Flickr 약관 | 사전학습에 이미 포함 |
| Objects365 | 데이터셋 자체 약관 미확인 (Ultralytics YAML의 AGPL은 코드에만 해당) | 학습 이미지 약 174만 장. 통째로 받지 않는다 |
| Roboflow Universe | 데이터셋마다 다름 (CC BY 4.0, 비공개 등) | 품질 편차가 크다. 라벨을 직접 검수한다 |

- 수 GB 이상 다운로드는 사용자 확인 후 진행한다(AGENTS.md 불변식 9).
- 받은 데이터와 라벨은 git에 올리지 않는다(`/data/`는 .gitignore). 출처·버전·라이선스·클래스 매핑·SHA256을 manifest로 남긴다.
- 공개 데이터의 클래스 이름을 우리 클래스로 바꾸는 매핑 표를 남긴다. 예: Open Images `Box` → `obstacle_low`. 매핑 근거도 함께 적는다.

## 7. 다음 할 일

1. 카메라와 리그가 준비되면 ① 사전학습 진단부터 한다.
2. ①의 결과로 클래스를 확정하고 docs/06·docs/21을 갱신한다.
3. 직접 촬영 → 라벨링 → Colab 노트북 ⑥으로 파인튜닝한다(docs/24 인계 규칙).

## 참고

- Open Images V7: <https://docs.ultralytics.com/datasets/detect/open-images-v7>, FiftyOne 로더 <https://docs.voxel51.com/dataset_zoo/datasets/open_images_v7.html>, 라이선스 <https://www.github.com/openimages/dataset/blob/main/READMEV2.md>
- Objects365: <https://docs.ultralytics.com/datasets/detect/objects365>
- Ultralytics 학습 팁(데이터 양·배경 이미지): <https://docs.ultralytics.com/yolov5/tutorials/tips_for_best_training_results>
- Roboflow Universe 예: <https://universe.roboflow.com/nurbanu/mydata_robotvacuum>
- 실내 로봇 데이터 예: Mendeley 합성 실내 데이터 <https://data.mendeley.com/datasets/nnph98d3kc>, YOLIC <https://arxiv.org/pdf/2307.06689>, 얇은 장애물 <https://arxiv.org/pdf/1708.04006>
