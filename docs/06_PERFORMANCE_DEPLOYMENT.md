# 06. 성능 예산·배포 방식·경량화

## 플랫폼

- 최종 시연은 Pi 4B 8GB에서 센서 수집·YOLO26n CPU 추론·융합·현장 웹을 로컬로 실행한다. PC는 개발·학습·내보내기·오프라인 검증에 사용한다. [보드 단독 결정](../archive/docs/19_ADR_AND_CHANGELOG.md#adr-011-2026-11-24--최종-시연은-보드-단독-pi-4b-측정-후-가속기-판단)
- Ubuntu 22.04 arm64와 ROS 2 Humble에서 사용할 설치·센서·녹화 명령은 [Pi 실습 가이드](../archive/docs/27_PI_FIELD_PROCEDURES.md)에 있다. 현재 현장 웹은 Pi 내부 ROS 2 토픽을 읽으며, 같은 LAN의 PC·휴대폰은 브라우저로 접속한다.
- 여러 호스트로 확장하는 경우 DDS 발견과 시계 동기화를 별도로 확인한다. 동일 호스트 재생을 기준선으로 둔다.

## 목표값과 측정값을 구분

| 항목 | 초기 TARGET(실측 아님) | 반드시 보고할 MEASURED |
|---|---|---|
| LiDAR 수집 | 약 10Hz (C1 전형적인 스펙) | 평균·분포·drop |
| 융합 갱신 | 10Hz 수준을 지향 | 유효 result rate |
| 경량 판단 및 융합 후처리 | p95 5ms 이내 목표 | 실제 p50/p95/p99 |
| 전체 경고 지연 | 운영 시나리오에 따른 예산 설정 | 카메라 관측→경고 출력 p50/p95/p99 |
| `camera_only` range 정확도 | `null` 유지 | 의미상 위반 0건을 회귀테스트 |
| 실시간 오류 처리 | bounded queue와 TTL | max backlog, stale ratio |

10Hz LiDAR라고 해서 모든 광선이 같은 순간에 획득되거나, YOLO와 합쳐진 전체 판단이 반드시 100ms 이내라고 단정할 수 없다.

현장 웹의 기본 2 Hz는 브라우저 표시용 요약 속도다. 융합 갱신 목표·원본 센서 수집률과 별도로 기록한다.

## 추론 최적화 순서

1. **동작하는 PyTorch 기준선 확보**: 정확도·시간 로그부터 확보.
2. 입력 이미지 크기 최적화: 작은 저형 장애물의 재현율 손실도 함께 평가.
3. 최신 프레임 우선 bounded queue: 오래된 영상 처리 backlog 금지.
4. YOLO 추론과 LiDAR 처리 병렬화, 단 결과 결합은 캡처 시각 기준.
5. Pi용 ONNX Runtime·NCNN 형식으로 내보내고 출력 헤드, 박스 좌표, 클래스 신뢰도를 PyTorch 기준과 비교.
6. 학습형 융합은 CPU small model 우선; GPU↔CPU 전송 비용 포함 측정.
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

GPU 추론 측정 시 asynchronous CUDA kernel launch 때문에 host-side `time.perf_counter`만 재면 실제 실행시간을 과소평가할 수 있다. 별도 CUDA event나 명시적 동기화 구간을 둔 정확한 벤치마크 방법을 사용.

## 안전 관점 예산

알림이 필요한 거리는 플랫폼 속도·운전자/제어 반응·제동거리·센서 최대 가시거리를 통해 결정되어야 한다. 수치가 정의되지 않았다면 '충분히 실시간'으로 표시하지 않는다. MVP는 **경고·시각화 시스템**이며 실제 제동 제어는 범위 외.

## 기록파일/버전 잠금

- `requirements-lock` 또는 실측 환경 보고서로 package version, Python, CUDA/torch, Ultralytics, ROS2 배포판, OS 버전 저장.
- `git rev-parse HEAD`, YOLO weights SHA256, tiny AI model SHA256, hardware calibration SHA256 기록.
- rosbag2 기록과 model inference 시간 등 원본 데이터는 버전·세션 정보와 연결.
