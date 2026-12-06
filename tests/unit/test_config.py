from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from yll.config import load_fusion_config, load_yaml
from yll.exceptions import ConfigError

CONFIGS = Path(__file__).resolve().parents[2] / "configs"


def test_fusion_config_loads_with_safe_defaults():
    cfg = load_fusion_config(CONFIGS / "fusion.yaml")
    assert cfg.jev.enabled is False
    assert cfg.range_estimation.image_estimator_enabled is False
    assert cfg.time.max_pair_skew_ms == 50.0
    assert len(cfg.config_hash()) == 64
    assert cfg.config_hash() == load_fusion_config(CONFIGS / "fusion.yaml").config_hash()


def _write(tmp_path, data) -> Path:
    path = tmp_path / "fusion.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["time"].pop("max_pair_skew_ms"),  # 숨은 기본값 금지: 누락은 오류
        lambda d: d["time"].update(max_pair_skew_ms=-5.0),
        lambda d: d["time"].update(time_domain="GPS"),
        lambda d: d["vision"].update(min_confidence=1.5),
        lambda d: d.update(typo_section={}),
    ],
)
def test_fusion_config_rejects_bad_values(tmp_path, mutate):
    data = load_yaml(CONFIGS / "fusion.yaml")
    mutate(data)
    with pytest.raises(ConfigError):
        load_fusion_config(_write(tmp_path, data))


def test_ros_config_keeps_qos_configurable():
    from yll.config import QosReliability, load_ros_config

    ros = load_ros_config(CONFIGS / "ros.yaml")
    assert ros.scan.topic == "/scan"
    assert ros.scan.qos.reliability is QosReliability.AUTO  # publisher QoS 확인 후 결정


def test_hardware_yaml_parses_and_keeps_todos_null():
    hw = load_yaml(CONFIGS / "hardware.yaml")
    assert hw["lidar"]["model"] == "RPLIDAR C1"
    assert hw["camera"]["model"] == "InnoMaker U20CAM-1080p-S1"
    assert hw["camera"]["horizontal_fov_deg"] is None  # 현장 확인 전 추정값을 넣지 않음
