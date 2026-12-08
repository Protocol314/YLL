# 07. 위험성·실험 안전·라이선스·데이터 보호

## 실험 안전 수칙

- 센서와 시험 표적을 고정하고 정지 상태에서 보정한다. 이동 시험은 통제된 평탄한 구획에서 무인·저속으로 진행하며 감시자와 물리적 정지 수단을 둔다.
- 영상에만 보이는 물체는 `CAMERA_ONLY`로 남긴다. 검증된 거리 추정이 없으면 `range_m=null`, `range_source=UNKNOWN`을 쓴다. 박스 안의 배경 반사나 시차 때문에 대응이 불확실하면 `AMBIGUOUS`로 표시한다.
- 센서 누락·지연·보정 불일치는 제한 상태로 표시한다. AI 결과, 점수 또는 타임아웃으로 유효한 근거리 LiDAR 경고를 해제하려면 명시적으로 검증한 안전 규칙을 적용한다. 결과는 측정한 실험 범위에서 해석한다.

## 라이선스 및 출처

- YOLO 코드·가중치는 사용 버전과 출처를 기록하고 공개·배포 전에 AGPL-3.0 조건이나 적용할 별도 라이선스를 확인한다. [Ultralytics 라이선스](https://www.ultralytics.com/license)
- Open Images·COCO의 주석과 원본 이미지 조건을 각각 확인한다. ADE20K는 연구·교육 조건을 따르고, 공개용 자료에는 배포 권한이 확인된 항목만 포함한다. [Open Images](https://storage.googleapis.com/openimages/web/factsfigures_v7.html#licenses) · [COCO](https://cocodataset.org/dataset/termsofuse.htm) · [ADE20K](https://ade20k.csail.mit.edu/)

## 데이터 보호

- 촬영 전에 목적·보관 기간·접근 권한을 정한다. 원본 영상·rosbag은 제한된 저장소에 두고 외부 공유본에서는 얼굴·차량번호 등 식별 정보를 가린다. 원본을 외부로 전송할 때는 별도 허용을 받는다.
