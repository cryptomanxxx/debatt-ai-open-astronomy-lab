"""Process-crash experiment on synthetic fixtures only. Linux, no network."""
import hashlib
import json
import os
import platform
import resource
import signal
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

FIXTURE = b"S" * 32768
LIMITS = {"cpu_seconds": 2, "address_space_bytes": 256 * 1024**2,
          "file_bytes": 65536, "core_bytes": 0, "wall_alarm_seconds": 5}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(record):
    return (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(path, record):
    temp = path.with_suffix(".tmp")
    with temp.open("xb") as stream:
        stream.write(encode(record))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    sync_directory(path.parent)


def fingerprint(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": sha(data)}


def crash():
    os.kill(os.getpid(), signal.SIGKILL)


def cleanup(path):
    path.unlink()
    sync_directory(path.parent)


def intent_for(case):
    return {"case": case.name, "simulated_timeout": True,
            "synthetic_partial": fingerprint(case / "mock.partial")}


def supervisor(case, point):
    partial = case / "mock.partial"
    if point == "legacy_after_cleanup":
        cleanup(partial)
        crash()
    if point == "before_intent":
        crash()
    intent = intent_for(case)
    publish(case / "intent.json", intent)
    if point == "after_intent":
        crash()
    cleanup(partial)
    if point == "after_cleanup":
        crash()
    publish(case / "terminal.json", {"status": "timeout", "intent": intent})
    assert point == "after_publish"
    crash()


def recover(case, expected):
    partial, journal, terminal = [case / n for n in ("mock.partial", "intent.json", "terminal.json")]
    if not journal.is_file():
        return "inconclusive_missing_intent"
    try:
        intent = json.loads(journal.read_bytes())
    except (ValueError, UnicodeError):
        return "blocked_invalid_intent"
    if intent != expected:
        return "blocked_invalid_intent"
    target = {"status": "timeout", "intent": intent}
    if terminal.is_file():
        if terminal.read_bytes() != encode(target) or partial.exists():
            return "blocked_conflicting_terminal"
        return "already_finalized"
    if partial.is_file():
        if fingerprint(partial) != intent["synthetic_partial"]:
            return "blocked_partial_mismatch"
        cleanup(partial)
    publish(terminal, target)
    return "recovered_timeout"


def snapshot(case):
    result = {}
    for name in ("mock.partial", "worker.json", "intent.json", "terminal.json"):
        path = case / name
        if path.is_file():
            result[name] = fingerprint(path)
            if name.endswith(".json"):
                result[name]["record"] = json.loads(path.read_bytes())
    return result


def launch(case, point):
    before = time.monotonic()
    pid = os.fork()
    if pid == 0:
        try:
            for k, v in ((resource.RLIMIT_CPU, LIMITS["cpu_seconds"]),
                         (resource.RLIMIT_AS, LIMITS["address_space_bytes"]),
                         (resource.RLIMIT_FSIZE, LIMITS["file_bytes"]),
                         (resource.RLIMIT_CORE, LIMITS["core_bytes"])):
                resource.setrlimit(k, (v, v))
            signal.alarm(LIMITS["wall_alarm_seconds"])
            supervisor(case, point)
        except BaseException as exc:
            print(f"synthetic supervisor error: {exc}", file=sys.stderr, flush=True)
        os._exit(99)
    _, status, usage = os.wait4(pid, 0)
    assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL, status
    return {"signal": "SIGKILL", "signal_number": os.WTERMSIG(status),
            "wall_seconds": round(time.monotonic() - before, 6),
            "child_cpu_seconds": round(usage.ru_utime + usage.ru_stime, 6),
            "child_peak_rss_kib": usage.ru_maxrss}


def run_case(root, scenario, point, expected_result):
    case = root / scenario
    case.mkdir()
    with (case / "mock.partial").open("xb") as stream:
        stream.write(FIXTURE)
        stream.flush()
        os.fsync(stream.fileno())
    publish(case / "worker.json", {"synthetic": True, "status": "running"})
    expected = intent_for(case)
    before = snapshot(case)
    process = launch(case, point)
    after_crash = snapshot(case)
    if scenario == "mismatch":
        (case / "mock.partial").write_bytes(b"synthetic tamper control")
    before_recovery = snapshot(case)
    actual = recover(case, expected)
    after_recovery = snapshot(case)
    assert actual == expected_result, (scenario, actual)
    assert after_recovery["worker.json"] == before["worker.json"]
    assert not (case / "data.fits").exists()
    if actual in ("recovered_timeout", "already_finalized"):
        assert not (case / "mock.partial").exists()
        assert after_recovery["terminal.json"]["record"] == {"status": "timeout", "intent": expected}
        again = recover(case, expected)
        assert again == "already_finalized"
        assert snapshot(case) == after_recovery
    else:
        again = None
        assert after_recovery == before_recovery
        assert "terminal.json" not in after_recovery
    return {"scenario": scenario, "crash_point": point, "expected_result": expected_result,
            "recovery_result": actual, "repeat_result": again, "process": process,
            "before_crash": before, "after_crash": after_crash,
            "before_recovery": before_recovery, "after_recovery": after_recovery,
            "final_fits_exists": False}


def main():
    revision = sys.argv[1]
    started = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        scenarios = [
            ("legacy", "legacy_after_cleanup", "inconclusive_missing_intent"),
            ("before_intent", "before_intent", "inconclusive_missing_intent"),
            ("after_intent", "after_intent", "recovered_timeout"),
            ("after_cleanup", "after_cleanup", "recovered_timeout"),
            ("after_publish", "after_publish", "already_finalized"),
            ("mismatch", "after_intent", "blocked_partial_mismatch"),
        ]
        cases = [run_case(root, *s) for s in scenarios]
    print(json.dumps({
        "kind": "synthetic-only, no FITS, network, production integration, or paid resources",
        "hypothesis": "A durable intent written before cleanup allows repeatable process-crash recovery without inventing evidence when intent is absent.",
        "started_utc": started, "baseline_revision": revision,
        "harness_sha256": sha(Path(__file__).read_bytes()), "fixture_sha256": sha(FIXTURE),
        "fixture_bytes": len(FIXTURE), "python": platform.python_version(),
        "system": platform.system(), "kernel": platform.release(),
        "limits": LIMITS, "cases": cases,
    }, indent=2))


if __name__ == "__main__":
    main()
