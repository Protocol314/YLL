# 03. 시스템 아키텍처와 공간·시간 보정

## 상위 흐름

```mermaid
flowchart TD
    CAM["USB 카메라 /camera/image_raw"] --> IMAGE["원본 영상·취득 시각"]
    LIDAR["RPLIDAR C1 /scan"] --> SCAN["원본 LaserScan"]
    IMAGE --> RECORD["rosbag2 원본 녹화"]
    SCAN --> RECORD
    IMAGE --> DETECT["AI ON · YOLO26n 검출"]
    IMAGE --> VIEW["Pi 웹 · 영상·레이더·박스"]
    SCAN --> NEAR["LiDAR 레이더·실측 근접 경고"]
    NEAR --> VIEW
    DETECT --> VIEW
    SCAN --> PREP["유효 광선 및 광선별 시각"]
    DETECT --> GATE["시각·보정 게이트"]
    PREP --> GATE
    CAL["검증된 K, D, T_camera_laser, 시계 오프셋"] --> GATE
    GATE -->|"조건 충족"| MATCH["영상 투영·후보 대응"]
    GATE -->|"시각·보정 미확정"| LIMITED["센서 개별 관측 또는 미확정"]
    MATCH --> POLICY["출처·거리·유효기간 규칙"]
    LIMITED --> POLICY
    POLICY --> VIEW
    POLICY --> EVAL["평가·진단 기록"]
```

카메라 영상과 LiDAR 실측 근접 경고는 웹에서 AI ON/OFF 각각 확인할 수 있다. 박스가 생긴 뒤에도 거리 연결은 공간·시간 보정과 표면 대응을 확인한 경우에만 수행한다.

## 물리적 배치

- **Pi 4B**는 Ubuntu 22.04 arm64·ROS 2 Humble에서 원본 토픽과 같은 호스트의 대시보드를 구동한다. 현장 원본은 rosbag2로 기록한다. [Pi 실행 런북](13_PI_WEEKEND_RUNBOOK.md)
- **Google Colab**의 T4·A100·G4 런타임을 모델 개발에 번갈아 사용했다. [Colab 인계](11_COLAB_HANDOFF.md)
- **Windows PC**는 가중치 변환, CPU 기준 추론, 오프라인 재생 검증에 사용한다. 무선 ROS 연결을 추가할 때는 PC/Pi 간 DDS 발견과 양쪽 시계를 별도로 확인한다. [성능·배포](06_PERFORMANCE_DEPLOYMENT.md)
- 라이다 스캔면·카메라 광축이 움직이지 않도록 한 판에 고정하고 장착 높이와 센서 중심 간 오프셋을 기록한다. [현장 장착·장치 식별](../archive/docs/27_PI_FIELD_PROCEDURES.md#3-고정과-장치-번호-확인)

## 출력 채널

| 채널 또는 출력 | 계약 |
| --- | --- |
| `/scan` | 원본 `LaserScan`. 전처리·위험 판정과 독립적으로 보존한다. |
| `/camera/image_raw`, `/camera/camera_info` | 원본 영상·취득 시각과 내부 보정 정보. |
| 영상 검출 | 원본 픽셀 좌표의 박스·클래스·신뢰도와 모델·취득 시각. |
| 융합 관측·진단 | 객체별 출처·거리 상태·유효시간 및 동기화·누락 상태. |
| 각도별 위험·가상 스캔 | 위험과 추정 거리의 파생 표현. 원본 센서 토픽과 분리한다. |

현재 Pi 웹은 두 원본 ROS 토픽을 구독한다. 추가 ROS 발행을 구현할 때는 [시간·QoS와 출력 토픽 예시](04_ROS2_YOLO_PIPELINE.md#토픽--서비스-예시)를 따른다.

## 순수 로직과 ROS 어댑터 분리

`src/yll`의 핵심 처리는 ROS 수집 어댑터와 분리한다. `yll.mock.MockVision`·`MockLidar`와 `yll.capture.ReplayAdapter`로 오프라인 검증을 재현한다. 데이터 타입은 [src/yll/types.py](../src/yll/types.py), 직렬화 규격은 [schemas](../schemas)를 기준으로 한다.

## 입력·출력 상태 전이

`CONFIRMED_FUSED`, `LIDAR_ONLY`, `CAMERA_ONLY`, `AMBIGUOUS`, `STALE`에 따라 거리와 경고 상태를 구분한다. 검증된 거리 추정기가 없는 `CAMERA_ONLY`에서는 `range_m=null`, `range_source=UNKNOWN`을 보존한다. 오래된 값에는 만료 상태를 붙이고, 현장 성능 지표에는 보정 버전과 평가 조건을 남긴다. [광선과 박스 대응](05_LIDAR_ASSOCIATION.md)

## 캘리브레이션

실제 명령과 기록 예시는 [Pi 현장 보정](../archive/docs/27_PI_FIELD_PROCEDURES.md#6-캘리브레이션)에 있다.

### 좌표 규칙

- `base_link`와 `laser`는 x 전방, y 좌측, z 상방을 쓴다. 실제 드라이버의 `frame_id`와 축을 확인한다.
- `camera_optical_frame`은 x 영상 우측, y 아래, z 광축 전방이다. `T_camera_laser`는 `laser` 좌표를 카메라 광학 좌표로 변환한다. 기본 단위는 미터와 라디안이다.

### 내부 보정

실제 운용 해상도로 체커보드를 여러 거리·위치·자세에서 촬영한다. 추정한 카메라 행렬 $K$, 왜곡 계수 $D$, 재투영 오차와 독립 이미지 오차를 남긴다. 보정 파일의 해상도와 YOLO 레터박스 역변환을 대조하고, 보정이 바뀌면 `calibration_id`와 파일 해시를 갱신한다.

### 외부 보정

카메라와 LiDAR가 공동 관측한 실제 표적으로 회전 $R_{CL}$과 이동 $t_{CL}$을 구한다. 축·변환 방향을 물리적 장착 위치와 대조하고, 추정에 쓰지 않은 최소 3개 거리와 3개 방위에서 재투영 오차와 실패 자세를 기록한다. 허용 오차는 독립 시험 전에 정한다.

### 시간 보정

카메라와 LiDAR가 같은 표적 통과를 관측하도록 기록한다. 영상 헤더와 관련 광선 시각으로 카메라−LiDAR 오프셋·지터를 계산하고 양방향 통과에서 비교한다. 광선별 시각은 검증된 `time_increment`로 계산한다. [시간·QoS 규칙](04_ROS2_YOLO_PIPELINE.md#시계스캔-시간-정책)

### 이상적인 2D LaserScan 투영

유효 거리 $r$과 각도 $\theta$인 광선은 다음과 같이 투영한다.

$$
p_L=[r\cos\theta,\ r\sin\theta,\ 0]^T,\qquad
p_C=R_{CL}p_L+t_{CL}
$$

왜곡을 제거한 영상에서 $p_C=(X_C,Y_C,Z_C)$의 픽셀은 다음과 같다.

$$
u=f_x X_C/Z_C+c_x,\qquad v=f_y Y_C/Z_C+c_y
$$

양의 깊이와 영상 범위를 검사한다. 왜곡이 있는 원본 좌표에는 왜곡 계수를 포함해 `cv2.projectPoints`로 투영한다. C1의 장착 기울기와 이상적인 스캔 평면 가정은 실측으로 확인한다.

### 관측 가능성과 한계

낮은 물체 뒤의 벽에서 반사가 오면 그 거리는 벽 거리다. 같은 영상 박스에 투영돼도 표면 대응 증거가 부족하면 `AMBIGUOUS`로 표시한다. 스캔 평면 밖의 물체는 영상 후보로 유지한다. 센서 원점이 다르므로 거리 가정 없이 카메라 방향을 LiDAR 원점의 방위로 바꾸기 어렵다.

### 바닥 평면 기반 추정(확장)

독립 검증을 마친 바닥 평면 $n^Tx+c=0$과 영상의 접점 광선 $x=o+\lambda d$가 있다면 $\lambda=-(n^To+c)/(n^Td)$로 교점을 구할 수 있다. $n^Td\approx0$, $\lambda\leq0$, 가림, 경사면, 바닥 접점이 없는 물체에서는 결과를 미확정으로 둔다. 검증된 확장 결과는 `estimated_range_m`에 기록한다.

### 게이트 통과 조건

1. 실제 장착 축과 변환 방향, 독립 표적의 거리·방위별 재투영 오차가 사전 기준을 충족한다.
2. 시간 오프셋·지터와 광선 시각 순서를 확인한다. 시간 기준이 다른 기록의 조합을 차단한다.
3. 음의 깊이·뒤쪽 반사·거리 미확정 영상 후보를 재생 시험에 포함한다.

## 장애 격리

| 실패 | 반응 |
| --- | --- |
| YOLO 오류·AI OFF | 원본 영상과 LiDAR 관측·근접 경고를 유지하고 추론 상태를 표시한다. |
| LiDAR 만료 | 카메라 후보를 보존하고 거리를 미확정으로 표시한다. |
| TF 누락·보정 불일치·시각 오류 | 교차 확인을 보류하고 센서별 관측과 진단을 남긴다. |
| 추론 만료 | 지난 프레임의 결과를 만료시키고 현재 취득 시각을 보존한다. |
