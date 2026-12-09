import io
import json
from unittest.mock import Mock

from astronomy_lab.live_probe import probe


def test_probe(tmp_path):
    opener = Mock()
    opener.open.side_effect = [
        io.BytesIO(b'{"result":"$$SOE data $$EOE"}'),
        io.BytesIO(b'{"status":"COMPLETE","data":[{"obsid":1}]}')]
    out = tmp_path / "run"
    assert probe(out, opener=opener)
    assert json.loads((out / "manifest.json").read_text())["mast"]["status"] == "response_received"


def test_budget(tmp_path):
    opener = Mock()
    opener.open.return_value = io.BytesIO(b"x" * 100)
    out = tmp_path / "run"
    assert not probe(out, opener=opener, budget=10)
    assert (out / "horizons.json").stat().st_size == 10
    assert opener.open.call_count == 1


def test_failure_continues(tmp_path):
    opener = Mock()
    opener.open.side_effect = [OSError("offline"), io.BytesIO(b'{"status":"COMPLETE","data":[1]}')]
    assert not probe(tmp_path / "run", opener=opener)
    assert opener.open.call_count == 2
