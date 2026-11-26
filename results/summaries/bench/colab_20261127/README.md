# Colab 학습 가중치 변환 확인 — PC CPU

2026-11-27(KST), Git HEAD `91fe49f1c4fdf62067fe490e050b4a1513f9c252`. 사용자 제공 학습·평가·변환 기록은 `results/summaries/colab/recovery_20261126T155859Z_0014d08c/`에 있다. 현장 성능·Pi 성능을 측정한 것이 아니다.

- 입력: 기존 `bus.jpg` 한 장, SHA-256 `c02019c4979c191eb739ddd944445ef408dad5679acab6fd520ef9d434bfbc63`.
- 원본: `weights/colab_yolo26n/best.pt`, SHA-256 `304d4f3a824702a398f703d65f02e50853c1ceb46295aa3d46ca3ac2109f2a07`.
- Windows 11, Intel64 Family 6 Model 186 Stepping 2, Python 3.12.13, Ultralytics 8.4.218; CPU 전용. 모델별 예열 3회 후 10회, confidence 0.20, `rect=False`.
- 동일 크기의 PT를 기준으로 ONNX·NCNN을 클래스와 IoU≥0.5로 대응. 320·640 모두 각 형식에서 7개 검출, 7개 대응, 누락·추가 0. JSON에 반올림된 좌표·점수 기준 최소 IoU 1.0000, 최대 점수 차이 0.0000. 반올림 전 완전 일치를 뜻하지 않는다.

| 입력 | PT wall p50 | ONNX wall p50 | NCNN wall p50 |
|---|---:|---:|---:|
| 320 | 18.022 ms | 10.533 ms | 20.968 ms |
| 640 | 32.458 ms | 22.250 ms | 45.966 ms |

각 측정은 이 이미지·PC·실행 조건의 소표본 결과이며 속도 순위 일반화, 실제 현장 정확도, Pi 지연 또는 안전성의 근거가 아니다. 320과 640은 서로 다른 입력이므로 두 크기 간 검출이 동일하다고 주장하지 않는다. p95 등 원자료는 각 JSON 참조.

## 재현 명령 구성

공통 명령은 `.venv\Scripts\python.exe tools/bench_yolo.py --image bus.jpg --runs 10 --warmup 3`이며, 각 명령에 아래 인자를 추가했다. 도구는 기존 결과를 덮어쓰지 않으므로 재실행 시 새 `--out`을 지정한다.

| 크기·형식 | `--model` | `--out` | `--reference` |
|---|---|---|---|
| 320 PT | `weights/colab_yolo26n/best.pt` | `pt_320.json` | 없음 |
| 320 ONNX | `weights/colab_yolo26n/edge/export_recovery_20261126T154412Z_833db5dd/best_320.onnx` | `onnx_320.json` | `pt_320.json` |
| 320 NCNN | `weights/colab_yolo26n/edge/export_recovery_20261126T154412Z_833db5dd/best_320_ncnn_model` | `ncnn_320.json` | `pt_320.json` |
| 640 PT | `weights/colab_yolo26n/best.pt` | `pt_640.json` | 없음 |
| 640 ONNX | `weights/colab_yolo26n/edge/export_recovery_20261126T154412Z_833db5dd/best_640.onnx` | `onnx_640.json` | `pt_640.json` |
| 640 NCNN | `weights/colab_yolo26n/edge/export_recovery_20261126T154412Z_833db5dd/best_640_ncnn_model` | `ncnn_640.json` | `pt_640.json` |

위 표의 `--out`·`--reference` 파일은 모두 `results/summaries/bench/colab_20261127/` 아래에 있으며 각 명령에 `--imgsz 320` 또는 `--imgsz 640`도 지정했다. NCNN 디렉터리 해시는 벤치 도구(내용만)와 내보내기 도구(상대 경로+내용)의 계산법이 다르므로 직접 비교하지 않는다. 내보내기 도구의 계산법으로 검증한 4종의 해시는 인계 `export_manifest.json`과 일치했다.
