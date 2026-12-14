# 06. 성능 예산·배포 방식·경량화

## 플랫폼

- 모델 개발에는 Google Colab의 T4·A100·G4 런타임을 번갈아 사용했다. Windows PC는 모델 내보내기, CPU 비교와 오프라인 재생 검증에 사용한다. [Colab 인계](11_COLAB_HANDOFF.md)
- 최종 시연은 Pi 4B 8GB에서 센서 수집·YOLO26n CPU 추론·융합·현장 웹을 로컬로 실행한다. [보드 단독 결정](../archive/docs/19_ADR_AND_CHANGELOG.md#adr-011-2026-11-24--최종-시연은-보드-단독-pi-4b-측정-후-가속기-판단)
- Ubuntu 22.04 arm64와 ROS 2 Humble에서 사용할 설치·센서·녹화 명령은 [Pi 실습 가이드](../archive/docs/27_PI_FIELD_PROCEDURES.md)에 있다. 현재 현장 웹은 Pi 내부 ROS 2 토픽을 읽으며, 같은 LAN의 PC·휴대폰은 브라우저로 접속한다.
- 여러 호스트로 확장하는 경우 DDS 발견과 시계 동기화를 별도로 확인한다. 동일 호스트 재생을 기준선으로 둔다.

## 목표값과 측정값을 구분

| 항목 | 초기 TARGET(실측 아님) | 반드시 보고할 MEASURED |
|---|---|---|
| 카메라 수집 | 운용 모드에서 약 30 fps | `/camera/image_raw` 수신률 |
| 웹 라이브 영상 | Pi JPEG 생성 목표 15 Hz, 브라우저에서 10 fps 이상 | Pi의 JPEG FPS와 브라우저의 실제 영상 FPS를 따로 기록 |
| LiDAR 수집 | 약 10Hz (C1 전형적인 스펙) | 평균·분포·drop |
| YOLO 결과 | 처리 시도 상한 5 Hz, Pi 실측 후 판단 | 새 추론 FPS, 취득→완료 지연 |
| 융합 갱신 | 10Hz 수준을 지향 | 유효 result rate |
| 경량 판단 및 융합 후처리 | p95 5ms 이내 목표 | 실제 p50/p95/p99 |
| 전체 경고 지연 | 운영 시나리오에 따른 예산 설정 | 카메라 관측→경고 출력 p50/p95/p99 |
| `camera_only` range 정확도 | `null` 유지 | 의미상 위반 0건을 회귀테스트 |
| 실시간 오류 처리 | bounded queue와 TTL | max backlog, stale ratio |

10Hz LiDAR라고 해서 모든 광선이 같은 순간에 획득되거나, YOLO와 합쳐진 전체 판단이 반드시 100ms 이내라고 단정할 수 없다.

### 현장 웹 영상 속도 확인

이전 구현은 Pi 영상 처리가 2 Hz였고, 브라우저는 레이더·판정 데이터와 JPEG를 500 ms 주기로 순차 요청했다. AI가 켜지면 YOLO를 먼저 실행한 뒤 JPEG를 만들었다. 현재 라이브 영상은 별도 최신 프레임 작업에서 JPEG를 만들고 브라우저가 독립적으로 가져온다. YOLO 결과는 같은 취득 프레임에서 생성한 별도 영상에 박스를 표시한다. 레이더·판정 요약은 기존 2 Hz 경로를 사용한다.

2026-12-14 실기기 배포에서 JPEG 생성 목표가 `--preview-hz 10`으로 지정돼 있었고, OFF에서 JPEG 간격의 중앙값은 101.6 ms였다. 직렬 다운로드·디코딩 경로를 쓰던 Chrome은 Pi가 만든 198장·192장 중 각각 176장·167장을 표시했다. 같은 Pi에서 JPEG 목표를 15 Hz로 설정하고 축소 후 색 변환과 고정 주기 처리를 적용했다. 브라우저는 최대 두 요청을 진행하며 디코딩 대기에는 최신 프레임 한 장을 둔다. 각 20초 재측정에서 JPEG는 OFF 14.98 FPS·ON 14.31 FPS, Chrome 표시는 두 구간 모두 13.60 FPS였다. [개선 전후 공개 집계](../results/summaries/bench/pi_20261214_field_results.json) · [Windows 자동 계측](13_PI_WEEKEND_RUNBOOK.md#windows에서-20초-offon-자동-계측)

1. [올인원 실행](13_PI_WEEKEND_RUNBOOK.md#pi-ssh에서-올인원-실행) 후 허용한 PC에서 대시보드를 전경에 둔다. 같은 장면에서 AI OFF와 AI ON을 각각 준비 후 20초씩 확인한다. 카메라 패널의 영상 표시에 나오는 실제 FPS, 진단의 Pi JPEG FPS, YOLO FPS를 나누어 기록한다.
2. Pi의 별도 SSH 창에서 원본 수신률을 확인한다. 대시보드 실행 중 같은 ROS 도메인을 사용한다.

   ```bash
   source /opt/ros/humble/setup.bash
   export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
   python3 "$HOME/yll/tools/pi/check_sensor_topics.py" --warmup 5 --duration 20
   ```

3. 원본 수신률이 낮으면 USB 입력부터 확인한다. 원본은 정상인데 Pi JPEG FPS가 낮으면 Pi의 부하와 영상 처리를 확인한다. Pi JPEG는 10 Hz 이상인데 화면만 낮으면 `--preview-width 320`으로 JPEG 전송량을 줄이고 같은 조건에서 다시 잰다. 이 옵션은 YOLO 입력 크기·가중치에 영향을 주지 않는다. 영상 FPS와 정량 검출 성능은 별도로 보고한다.

이번 비교에서는 거리 오차를 평가에서 제외하고 LiDAR 실측 거리를 사용한다. 화면의 AI OFF/ON은 YOLO가 제공하는 추가 영상 검출을 확인하는 조건이다. 경량 판단 모델의 효과를 따로 평가할 때는 검증한 입력을 두 조건에서 동일하게 쓰고, 같은 YOLO 출력에 판단 모델을 적용하기 전후의 이벤트 단위 정밀도·재현율과 미탐을 비교한다. 현재 경량 모델은 YOLO 박스나 클래스를 직접 바꾸는 기능이 없다.

## 추론 최적화 순서

1. **동작하는 PyTorch 기준선 확보**: 정확도·시간 로그부터 확보.
2. 입력 이미지 크기 최적화: 작은 저형 장애물의 재현율 손실도 함께 평가.
3. 최신 프레임 우선 bounded queue: 오래된 영상 처리 backlog 금지.
4. YOLO 추론과 LiDAR 처리 병렬화, 단 결과 결합은 캡처 시각 기준.
5. Pi용 ONNX Runtime·NCNN 형식으로 내보내고 출력 헤드, 박스 좌표, 클래스 신뢰도를 PyTorch 기준과 비교.
6. 경량 융합 모델의 CPU 추론 시간을 영상 검출과 별도로 측정.
7. 보유한 Pi 4B에서 먼저 재고, 요구 갱신율에 미달한 경우 가속기 도입을 검토.

## Pi 4B 벤치마크

센서와 라이브 화면은 [Pi 실습 가이드](../archive/docs/27_PI_FIELD_PROCEDURES.md)로 확인한다. 아래 절차는 **같은 이미지에서 형식별 검출 일치와 CPU 추론 시간**을 재는 별도 시험이다.

1. PC에서 사용할 기준 모델을 `tools/export_edge_models.py`로 NCNN·ONNX(입력 320·640)로 내보낸다. 기존 내보내기 파일을 쓸 때는 원본과 산출물의 해시를 인계 기록과 대조한다.
2. Pi의 YLL 사본에 `data/bench/bus.jpg`를 같은 상대 위치에 복사한다. 사전학습 모델은 `weights/edge/`와 `results/summaries/bench/pc_cpu/pc_pt_{320,640}.json`, Colab 학습 모델은 `weights/colab_yolo26n/edge/export_recovery_20261126T154412Z_833db5dd/` 전체와 `results/summaries/bench/colab_20261127/pt_{320,640}.json`을 각각 복사한다.
3. [실습 가이드의 YOLO 환경 준비](../archive/docs/27_PI_FIELD_PROCEDURES.md#54-yolo와-경량-판단-모델)를 따른 뒤 Pi의 YLL 루트에서 두 프로필 중 준비한 것을 실행한다.

   ```bash
   bash tools/pi/bench_edge.sh "$HOME/yll-edge-venv" 50 pretrained
   bash tools/pi/bench_edge.sh "$HOME/yll-edge-venv" 50 colab
   ```

4. `results/bench/`에 생성된 장치 상태와 크기·형식별 결과를 확인한다. PC 결과와의 검출 차이, Pi p50·p95·p99, 전원·온도·스로틀링 상태를 기록한다. 전체 센서 결합 지연과 드롭은 별도 동시 구동 시험에서 측정한다.

PC CPU 기준은 [사전학습 모델 기록](../results/summaries/bench/pc_cpu/)과 [Colab 학습 모델 기록](../results/summaries/bench/colab_20261127/README.md)에 있다. 준비 당시의 PC 비교표와 우노 검토 근거는 [초기 하드웨어 검토](../archive/docs/23_HARDWARE_BOM.md)에 보존했다. Pi 실측은 아직 없다.

## 로그 필드와 구간

```text
t_capture, t_sensor_receive, t_vision_queue,
t_vision_start, t_vision_end,
t_association_start, t_association_end,
t_ml_start, t_ml_end, t_publish,
scan_first_ray, scan_last_ray,
clock_offset_estimate_ns, queue_depth, source_age_ms
```

## 안전 관점 예산

알림이 필요한 거리는 플랫폼 속도·운전자/제어 반응·제동거리·센서 최대 가시거리를 통해 결정되어야 한다. 수치가 정의되지 않았다면 '충분히 실시간'으로 표시하지 않는다. MVP는 **경고·시각화 시스템**이며 실제 제동 제어는 범위 외.

## 기록파일/버전 잠금

- 실행 환경 기록에 Python·PyTorch·Ultralytics 버전, Colab 학습 세션에 배정된 GPU와 CUDA 버전, Pi의 OS·ROS 2 배포판을 저장.
- `git rev-parse HEAD`, YOLO weights SHA256, tiny AI model SHA256, hardware calibration SHA256 기록.
- rosbag2 기록과 model inference 시간 등 원본 데이터는 버전·세션 정보와 연결.
