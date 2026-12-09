import json
import pytest
from astronomy_lab.experiment_queue import LIMITS, load_request, validate_request


def request():
    return dict(schema_version=1, id="sedna-pilot-005", source="mast",
                hypothesis="Archive returns usable metadata",
                acceptance="Completed nonempty response", limits=dict(LIMITS))


def test_valid(tmp_path):
    p = tmp_path / "sedna-pilot-005.json"
    p.write_text(json.dumps(request()))
    assert load_request(p) == request()


@pytest.mark.parametrize("key,value", [
    ("paid_resources", True), ("response_bytes", 524289),
    ("wall_seconds", 121), ("cpu_seconds", True), ("address_space_bytes", 0),
    ("output_file_bytes", -1)])
def test_budget(key, value):
    r = request()
    r["limits"][key] = value
    with pytest.raises(ValueError):
        validate_request(r)


@pytest.mark.parametrize("key,value", [
    ("id", "../escape"), ("source", "shell"), ("schema_version", True),
    ("hypothesis", ""), ("acceptance", None)])
def test_reject_request(key, value):
    r = request()
    r[key] = value
    with pytest.raises(ValueError):
        validate_request(r)


def test_duplicate_json(tmp_path):
    p = tmp_path / "sedna-pilot-005.json"
    p.write_text('{"id":"a","id":"b"}')
    with pytest.raises(ValueError, match="Duplicate"):
        load_request(p)


def test_filename(tmp_path):
    p = tmp_path / "other.json"
    p.write_text(json.dumps(request()))
    with pytest.raises(ValueError, match="Filename"):
        load_request(p)
