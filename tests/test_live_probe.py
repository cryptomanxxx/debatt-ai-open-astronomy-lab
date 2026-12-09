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


def test_manifest_before_network(tmp_path):
    import hashlib

    out = tmp_path / "run"
    opener = Mock()
    payload = b'{"result":"$$SOE data $$EOE"}'

    def open_request(*args, **kwargs):
        manifest = json.loads((out / "manifest.json").read_text())
        assert manifest["run"]["limits"]["response_bytes"] == 5 * 1024**2
        assert manifest["horizons"]["url"]
        assert manifest["mast"]["request_body"]
        return io.BytesIO(payload)

    opener.open.side_effect = open_request
    assert not probe(out, opener=opener)
    manifest = json.loads((out / "manifest.json").read_text())
    for name in ("horizons", "mast"):
        assert manifest[name]["sha256"] == hashlib.sha256(payload).hexdigest()


def test_partial_response_checksum(tmp_path):
    import hashlib

    class BrokenResponse(io.BytesIO):
        def read(self, size=-1):
            if self.tell():
                raise OSError("connection lost")
            return super().read(size)

    opener = Mock()
    opener.open.side_effect = [BrokenResponse(b"partial"), OSError("offline")]
    out = tmp_path / "run"
    assert not probe(out, opener=opener)
    record = json.loads((out / "manifest.json").read_text())["horizons"]
    assert record["status"] == "failed"
    assert record["bytes"] == 7
    assert record["sha256"] == hashlib.sha256(b"partial").hexdigest()


def test_mast_only(tmp_path):
    opener = Mock()
    opener.open.return_value = io.BytesIO(b'{"status":"COMPLETE","data":[1]}')
    out = tmp_path / "run"
    assert probe(out, opener=opener, source="mast")
    opener.open.assert_called_once()
    assert opener.open.call_args.kwargs["timeout"] == 45
    manifest = json.loads((out / "manifest.json").read_text())
    assert "horizons" not in manifest
    assert manifest["run"]["source"] == "mast"


def test_mast_open_timeout_retry(tmp_path):
    opener = Mock()
    opener.open.side_effect = [TimeoutError("timeout"), io.BytesIO(b'{"status":"COMPLETE","data":[1]}')]
    out = tmp_path / "run"
    assert probe(out, opener=opener, source="mast")
    attempts = json.loads((out / "manifest.json").read_text())["mast"]["open_attempts"]
    assert [a["status"] for a in attempts] == ["failed", "opened"]


def test_mast_retry_ceiling(tmp_path):
    opener = Mock()
    opener.open.side_effect = TimeoutError("timeout")
    assert not probe(tmp_path / "run", opener=opener, source="mast")
    assert opener.open.call_count == 2


def test_mast_sector5_request():
    from urllib.parse import parse_qs
    from astronomy_lab.live_probe import QUERIES

    request = json.loads(parse_qs(QUERIES["mast"][1].decode())["request"][0])
    filters = {f["paramName"]: f["values"] for f in request["params"]["filters"]}
    assert filters == {"obs_collection": ["TESS"], "dataRights": ["PUBLIC"],
                       "obs_id": ["tess-s0005-1-4"], "dataproduct_type": ["image"]}
    assert request["pagesize"] == 5
    assert request["page"] == 1


def test_product_probe(tmp_path):
    from urllib.parse import parse_qs
    from astronomy_lab.live_probe import QUERIES
    request = json.loads(parse_qs(QUERIES["products"][1].decode())["request"][0])
    assert request["service"] == "Mast.Caom.Products"
    assert request["params"] == {"obsid": "61577643"}
    assert request["page"] == 1
    assert request["pagesize"] == 100
    opener = Mock()
    opener.open.return_value = io.BytesIO(b'{"status":"COMPLETE","data":[{"dataURI":"example"}]}')
    out = tmp_path / "run"
    assert probe(out, opener=opener, source="products")
    opener.open.assert_called_once()
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["products"]["status"] == "response_received"
    assert "mast" not in manifest


def test_product_timeout_retry(tmp_path):
    opener = Mock()
    opener.open.side_effect = [TimeoutError("timeout"), io.BytesIO(b'{"status":"COMPLETE","data":[1]}')]
    out = tmp_path / "run"
    assert probe(out, opener=opener, source="products")
    record = json.loads((out / "manifest.json").read_text())["products"]
    assert [a["status"] for a in record["open_attempts"]] == ["failed", "opened"]
    assert opener.open.call_count == 2


def test_product_retry_ceiling(tmp_path):
    opener = Mock()
    opener.open.side_effect = TimeoutError("timeout")
    assert not probe(tmp_path / "run", opener=opener, source="products")
    assert opener.open.call_count == 2
