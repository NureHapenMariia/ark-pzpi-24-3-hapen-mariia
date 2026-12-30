import pytest

from iot import config as cfgmod
from iot.buffer import Buffer
from iot.client import IoTClient
from iot.network import NetworkError
from iot.sensors import SensorSimulator, is_valid


def make(tmp_path, **kw):
    cfg = cfgmod.Config(api_key="k", session_id="s", batch_size=3, **kw)
    return cfg, Buffer(str(tmp_path / "b.json"), 500)


def test_sensor_values_valid():
    s = SensorSimulator(seed=1)
    assert all(is_valid(s.read()) for _ in range(50))


def test_invalid_measurement_detected():
    assert not is_valid({"temperature_c": 200, "humidity_pct": 40, "illuminance_lux": 1})


def test_batch_sent_and_buffer_cleared(tmp_path):
    cfg, buf = make(tmp_path)
    sent = []
    c = IoTClient(cfg, SensorSimulator(1), buf, lambda cf, items: sent.append(items) or {"saved": len(items)})
    for _ in range(3):
        c.tick()
    assert len(sent) == 1 and len(sent[0]) == 3 and len(buf) == 0


def test_data_kept_when_server_down(tmp_path):
    cfg, buf = make(tmp_path)

    def fail(cf, items):
        raise NetworkError("down")
    c = IoTClient(cfg, SensorSimulator(1), buf, fail)
    for _ in range(3):
        c.tick()
    assert len(buf) == 3 and c.stats["failed_sends"] == 1
    c.sender = lambda cf, items: {"saved": len(items)}    
    assert c.flush() and len(buf) == 0


def test_buffer_persists_after_restart(tmp_path):
    path = str(tmp_path / "b.json")
    Buffer(path).add({"x": 1})
    assert len(Buffer(path)) == 1


def test_buffer_limit(tmp_path):
    b = Buffer(str(tmp_path / "b.json"), limit=3)
    for i in range(5):
        b.add({"i": i})
    assert [m["i"] for m in b.items] == [2, 3, 4]


def test_config_set_validation_and_reset(tmp_path):
    p = str(tmp_path / "c.json")
    cfg = cfgmod.Config(api_key="k", session_id="s")
    with pytest.raises(ValueError):
        cfgmod.set_param(cfg, "interval_sec", "0")
    with pytest.raises(ValueError):
        cfgmod.set_param(cfg, "power_mode", "turbo")
    cfgmod.set_param(cfg, "batch_size", "10")
    cfgmod.save(cfg, p)
    assert cfgmod.load(p).batch_size == 10
    r = cfgmod.reset(p)
    assert r.batch_size == 5 and r.api_key == "k"


def test_eco_mode_doubles_pause(tmp_path):
    cfg, buf = make(tmp_path, interval_sec=2.0, power_mode="eco")
    assert IoTClient(cfg, SensorSimulator(1), buf).pause() == 4.0