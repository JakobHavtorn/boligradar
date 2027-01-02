"""Stores when each source was read for each area, and how that went."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import datetime
from typing import NamedTuple

from boligradar.app.storage import sentences
from boligradar.app.storage.database import Database
from boligradar.model import Area, HomeType, Sentence, SourceWarning, TextKey, sentence

# What the searches need: the home types to collect in each area.
type Wanted = Mapping[Area, frozenset[HomeType]]


class RunResult(NamedTuple):
    home_types: frozenset[HomeType]  # what the run asked for
    complete: bool
    # The warnings of a run, each with its kind, site and homes, or the sentences of a run from before
    # them, or the error of a failed run.
    message: tuple[SourceWarning | Sentence, ...]
    # The end of the last complete run for the same home types, which can be an earlier one.
    last_complete: datetime | None
    finished: datetime  # the end of this run
    covered: bool  # False when the index cannot ask about the area


class RunStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def start(self, source: str, area: Area, home_types: Iterable[HomeType], at: datetime) -> int:
        with self._database.connect() as db:
            run_id = db.execute(
                "INSERT INTO runs (source, area, home_types, started) VALUES (?, ?, ?, ?)",
                (source, str(area), _joined(home_types), at.isoformat()),
            ).lastrowid
        assert run_id is not None
        return run_id

    def finish(
        self,
        run_id: int,
        at: datetime,
        found: int | None,
        message: Sequence[Sentence | SourceWarning] | None,
        *,
        complete: bool,
        covered: bool = True,
    ) -> None:
        """`found` is None when the run did not reach the end of the result list.

        `message` is the warnings of a complete run, each with its kind, site and homes, or the
        sentences of a failed run. `covered` is False when the index cannot ask about the area.
        """
        with self._database.connect() as db:
            db.execute(
                """UPDATE runs SET finished = ?, found = ?, message = ?, complete = ?, covered = ?
                    WHERE id = ?""",
                (
                    at.isoformat(),
                    found,
                    None if message is None else sentences.write_runs(message),
                    complete,
                    covered,
                    run_id,
                ),
            )

    def close_interrupted(self, at: datetime) -> None:
        """Close the runs that stopped with the program. Call it only while no other run can be active."""
        stopped = sentences.write((sentence(TextKey.RUN_STOPPED),))
        with self._database.connect() as db:
            db.execute(
                "UPDATE runs SET finished = ?, message = ? WHERE finished IS NULL",
                (at.isoformat(), stopped),
            )

    def results(self) -> dict[tuple[str, Area], RunResult]:
        """The result of the last finished run for each source and area."""
        with self._database.connect() as db:
            rows = db.execute(
                """SELECT source, area, home_types, message, complete, finished, covered,
                    (SELECT max(finished) FROM runs AS earlier
                     WHERE earlier.source = runs.source AND earlier.area = runs.area
                         AND earlier.home_types = runs.home_types AND earlier.complete)
                    AS last_complete
                FROM runs WHERE id IN
                    (SELECT max(id) FROM runs WHERE finished IS NOT NULL GROUP BY source, area)
                """
            ).fetchall()
        return {
            (row["source"], Area.parse(row["area"])): RunResult(
                frozenset(HomeType(name) for name in row["home_types"].split(",")),
                bool(row["complete"]),
                sentences.runs(row["message"]) if row["message"] else (),
                datetime.fromisoformat(row["last_complete"]) if row["last_complete"] else None,
                datetime.fromisoformat(row["finished"]),
                bool(row["covered"]),
            )
            for row in rows
        }

    def switch_on(self, sources: Collection[str], at: datetime) -> None:
        """Remember since when these indexes are switched on, and forget all others."""
        with self._database.connect() as db:
            known = {row["source"] for row in db.execute("SELECT source FROM indexes")}
            db.executemany("DELETE FROM indexes WHERE source = ?", [(one,) for one in known - set(sources)])
            db.executemany(
                "INSERT INTO indexes (source, on_since) VALUES (?, ?)",
                [(one, at.isoformat()) for one in sources if one not in known],
            )

    def is_first_run(self, source: str, area: Area, home_type: HomeType) -> bool:
        """Whether no run for this type and area was complete since the index was last switched on."""
        with self._database.connect() as db:
            return not db.execute(
                """SELECT EXISTS (SELECT 1 FROM runs WHERE source = ? AND area = ? AND complete
                    AND instr(',' || home_types || ',', ',' || ? || ',')
                    AND started >= coalesce(
                        (SELECT on_since FROM indexes WHERE indexes.source = runs.source), ''))""",
                (source, str(area), home_type),
            ).fetchone()[0]

    def last_found(self, source: str, area: Area, home_types: Iterable[HomeType]) -> int | None:
        """How many homes the last complete result list for the same home types had."""
        with self._database.connect() as db:
            row = db.execute(
                """SELECT found FROM runs WHERE source = ? AND area = ? AND home_types = ?
                    AND found IS NOT NULL ORDER BY id DESC LIMIT 1""",
                (source, str(area), _joined(home_types)),
            ).fetchone()
        return int(row["found"]) if row else None


def _joined(home_types: Iterable[HomeType]) -> str:
    return ",".join(sorted(home_types))
