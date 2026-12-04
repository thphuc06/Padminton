"""Two transactions that really overlap, for the NFR-08 concurrency tests.

The second transaction gets its connection before the first one starts, so opening a
connection (slow at times on Docker Desktop) is never mistaken for waiting on a lock. The first
transaction then runs and stays open until PostgreSQL reports the second one waiting on a lock
(pg_stat_activity), and only then commits. The result says how the second one ended.
"""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import Connection, Engine, text

TIMEOUT_SECONDS = 30


@dataclass
class RaceResult:
    first: object  # what the first transaction returned
    waited: bool  # the second transaction waited on a lock held by the first one
    outcome: str  # "committed", or the name of the exception the second transaction raised
    trace: list[str]  # steps of the second transaction, for a clear failure message


def _waits_for_a_lock(engine: Engine, pid: int) -> bool:
    deadline = time.monotonic() + TIMEOUT_SECONDS
    with engine.connect() as monitor:
        while time.monotonic() < deadline:
            event = monitor.execute(
                text("select wait_event_type from pg_stat_activity where pid = :pid"),
                {"pid": pid},
            ).scalar_one_or_none()
            if event == "Lock":
                return True
            monitor.rollback()  # pg_stat_activity is a snapshot per transaction
            time.sleep(0.05)
    return False


def race(
    engine: Engine,
    first: Callable[[Connection], object],
    second: Callable[[Connection], object],
) -> RaceResult:
    """Run `first` and `second` in two concurrent transactions, `first` committing first."""
    trace: list[str] = []
    outcome: list[str] = []
    pid: list[int] = []
    connected, go = threading.Event(), threading.Event()

    def second_transaction() -> None:
        try:
            with engine.connect() as connection:
                pid.append(connection.execute(text("select pg_backend_pid()")).scalar_one())
                connection.rollback()
                trace.append("connected")
                connected.set()
                if not go.wait(TIMEOUT_SECONDS):
                    trace.append("never started")
                    return
                with connection.begin():
                    trace.append("started")
                    second(connection)
            outcome.append("committed")
        except Exception as error:  # the type of business error is the result under test
            outcome.append(type(error).__name__)
        finally:
            connected.set()
            trace.append("ended")

    worker = threading.Thread(target=second_transaction)
    worker.start()
    try:
        assert connected.wait(TIMEOUT_SECONDS) and pid, f"no connection: {trace}"
        with engine.begin() as connection:
            first_result = first(connection)
            go.set()
            waited = _waits_for_a_lock(engine, pid[0])
    finally:
        go.set()  # never leave the second transaction waiting for the signal
        worker.join(TIMEOUT_SECONDS)
    assert not worker.is_alive(), f"the second transaction did not end: {trace}"
    ended = outcome[0] if outcome else "not run"
    return RaceResult(first=first_result, waited=waited, outcome=ended, trace=trace)
