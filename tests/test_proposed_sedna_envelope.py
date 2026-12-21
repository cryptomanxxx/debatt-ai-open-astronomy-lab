"""Synthetic OAL-004 design test only. No real data, jobs, credentials or network."""
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

MIB = 1024**2
WINDOW = 14 * 24 * 3600
IMAGE_CAP = 40 * MIB
AGGREGATE_CAP = 80 * MIB
WORKER_SECONDS = 180
A = "https://synthetic.invalid/approved/A"
B = "https://synthetic.invalid/approved/B"
REVISION = "synthetic-base-1"


class Denied(Exception):
    pass


@dataclass(frozen=True)
class SyntheticApproval:
    products: tuple[str, ...] = (A, B)
    revision: str = REVISION
    start: int = 0
    end: int = WINDOW
    attempt_cap: int = 2
    byte_cap: int = AGGREGATE_CAP
    owner_verified: bool = True
    revoked: bool = False


@contextmanager
def tx(db):
    connection = sqlite3.connect(db, timeout=3, isolation_level=None)
    try:
        # A writer lock covers reading counters and inserting the reservation.
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def setup(db):
    with tx(db) as c:
        c.execute(
            "CREATE TABLE attempt(id TEXT PRIMARY KEY, product TEXT NOT NULL UNIQUE, "
            "bytes INTEGER NOT NULL, state TEXT NOT NULL, outcome TEXT)"
        )


def claim(db, approval, *, attempt, product, now=0, revision=REVISION,
          free_quota=False, zero_cost=False, redirect=False):
    """Reserve the full payload ceiling before work, never refund it in the model."""
    with tx(db) as c:
        if not approval.owner_verified or approval.revoked:
            raise Denied("approval")
        if not 0 < approval.end - approval.start <= WINDOW:
            raise Denied("duration")
        if not approval.start <= now < approval.end or now + WORKER_SECONDS > approval.end:
            raise Denied("time")
        if revision != approval.revision:
            raise Denied("revision")
        if (not 0 < approval.attempt_cap <= 2 or not 0 < approval.byte_cap <= AGGREGATE_CAP
                or not 0 < len(approval.products) <= 2
                or len(set(approval.products)) != len(approval.products)):
            raise Denied("limits")
        if product not in approval.products:
            raise Denied("source")
        if not free_quota or not zero_cost:
            raise Denied("cost")
        if redirect:
            raise Denied("redirect")
        rows = c.execute("SELECT id, product, bytes, state FROM attempt").fetchall()
        if any(a == attempt or p == product for a, p, _, _ in rows):
            raise Denied("replay")
        if any(s != "archived" for _, _, _, s in rows):
            raise Denied("previous attempt lacks verified archive")
        if len(rows) >= approval.attempt_cap:
            raise Denied("attempt ceiling")
        if sum(b for _, _, b, _ in rows) + IMAGE_CAP > approval.byte_cap:
            raise Denied("payload ceiling")
        c.execute("INSERT INTO attempt VALUES (?, ?, ?, 'reserved', NULL)",
                  (attempt, product, IMAGE_CAP))


def record_terminal(db, attempt, outcome):
    if outcome not in ("failed", "passed"):
        raise ValueError("synthetic terminal outcome required")
    with tx(db) as c:
        n = c.execute("UPDATE attempt SET state='terminal', outcome=? WHERE id=? AND state='reserved'",
                      (outcome, attempt)).rowcount
        if n != 1:
            raise Denied("missing reservation")


def archive(db, attempt, evidence_verified):
    if not evidence_verified:
        raise Denied("archive verification")
    with tx(db) as c:
        n = c.execute("UPDATE attempt SET state='archived' WHERE id=? "
                      "AND state='terminal'", (attempt,)).rowcount
        if n != 1:
            raise Denied("missing terminal record")


def bounded_payload(chunks):
    """Exercise the payload ceiling with in-memory bytes, not a network stream."""
    accepted = 0
    for data in chunks:
        if accepted + len(data) > IMAGE_CAP:
            raise Denied("image payload")
        accepted += len(data)
    return accepted


class EnvelopeProof(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "fixture.sqlite3"
        self.permit = SyntheticApproval()
        setup(self.db)

    def launch(self, attempt="first", product=A, approval=None, **changes):
        kwargs = dict(attempt=attempt, product=product, free_quota=True, zero_cost=True)
        return claim(self.db, approval or self.permit, **(kwargs | changes))

    def seal(self, id="first", outcome="failed"):
        record_terminal(self.db, id, outcome)
        archive(self.db, id, evidence_verified=True)

    def test_one_known_product_does_not_unlock_second_slot(self):
        self.launch(approval=replace(self.permit, products=(A,)))
        self.seal()
        with self.assertRaisesRegex(Denied, "source"):
            self.launch("second", B, approval=replace(self.permit, products=(A,)))

    def test_invalid_or_revoked_approval(self):
        for changed in ({"owner_verified": False}, {"revoked": True}):
            with self.subTest(changed=changed), self.assertRaisesRegex(Denied, "approval"):
                self.launch(approval=replace(self.permit, **changed))

    def test_window_rejects_early_expired_and_insufficient_time(self):
        for now in (-1, WINDOW, WINDOW-179):
            with self.subTest(now=now), self.assertRaisesRegex(Denied, "time"):
                self.launch(now=now)
        self.launch(now=WINDOW-180)

    def test_window_over_14_days(self):
        with self.assertRaisesRegex(Denied, "duration"):
            self.launch(approval=replace(self.permit, end=WINDOW+1))

    def test_wrong_code_revision(self):
        with self.assertRaisesRegex(Denied, "revision"):
            self.launch(revision="wrong")

    def test_exact_source_and_redirect_guard(self):
        for product in (A+"?x=1", A+"/", A.replace("synthetic", "other")):
            with self.subTest(product=product), self.assertRaisesRegex(Denied, "source"):
                self.launch(product=product)
        with self.assertRaisesRegex(Denied, "redirect"):
            self.launch(redirect=True)

    def test_both_cost_conditions_are_required(self):
        for changed in ({"zero_cost": False}, {"free_quota": False}):
            with self.subTest(changed=changed), self.assertRaisesRegex(Denied, "cost"):
                self.launch(**changed)

    def test_failure_consumes_slot_and_reopening_database_does_not_replay(self):
        self.launch()
        self.seal(outcome="failed")
        with tx(self.db) as c:
            self.assertEqual(c.execute("SELECT state,outcome FROM attempt").fetchone(),
                             ("archived", "failed"))
        for attempt, product in (("other-id", A), ("first", B)):
            with self.subTest(attempt=attempt, product=product), self.assertRaisesRegex(Denied, "replay"):
                self.launch(attempt=attempt, product=product)

    def test_crash_and_unverified_archive_prevent_next_attempt(self):
        self.launch()
        with self.assertRaisesRegex(Denied, "missing terminal"):
            archive(self.db, "first", evidence_verified=True)
        with self.assertRaisesRegex(Denied, "archive"):
            self.launch("second", B)
        record_terminal(self.db, "first", "failed")
        with self.assertRaisesRegex(Denied, "archive"):
            archive(self.db, "first", evidence_verified=False)
        with self.assertRaisesRegex(Denied, "archive"):
            self.launch("second", B)
        archive(self.db, "first", evidence_verified=True)
        self.launch("second", B)

    def test_aggregate_reservation_is_conservative(self):
        small = replace(self.permit, byte_cap=60*MIB)
        self.launch(approval=small)
        self.seal()
        with self.assertRaisesRegex(Denied, "payload ceiling"):
            self.launch("second", B, approval=small)

    def test_exact_image_cap_and_one_excess_byte(self):
        block = bytes(MIB)
        self.assertEqual(bounded_payload([block]*40), 40*MIB)
        with self.assertRaisesRegex(Denied, "image payload"):
            bounded_payload([block]*40+[b"x"])

    def test_attempt_ceiling_can_be_less_than_product_count(self):
        one = replace(self.permit, attempt_cap=1)
        self.launch(approval=one)
        self.seal()
        with self.assertRaisesRegex(Denied, "attempt ceiling"):
            self.launch("second", B, approval=one)

    def test_two_sequential_reservations_consume_80_mib(self):
        self.launch()
        self.seal()
        self.launch("second", B)
        self.seal("second", "passed")
        with tx(self.db) as c:
            self.assertEqual(c.execute("SELECT count(*),sum(bytes) FROM attempt").fetchone(),
                             (2, 80*MIB))

    def test_competing_claims_cannot_both_win(self):
        barrier = threading.Barrier(2)
        def compete(pair):
            barrier.wait(timeout=3)
            try:
                self.launch(*pair)
                return "reserved"
            except Denied as exc:
                return str(exc)
        with ThreadPoolExecutor(2) as pool:
            result = sorted(pool.map(compete, (("first", A), ("second", B))))
        self.assertEqual(result, ["previous attempt lacks verified archive", "reserved"])

    def test_modified_hard_ceilings_rejected(self):
        for changed in ({"byte_cap": 81*MIB}, {"attempt_cap": 3}, {"products": (A, A)}):
            with self.subTest(changed=changed), self.assertRaisesRegex(Denied, "limits"):
                self.launch(approval=replace(self.permit, **changed))
