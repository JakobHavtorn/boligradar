"""Stores the user's own tags, and which homes have them. All searches share them.

A favourite is the tag that always exists. The user cannot rename or delete it.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from enum import StrEnum
from typing import NamedTuple

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import MEMBERS, first_id
from boligradar.model import Sentence, TextKey, in_english, sentence

LONGEST_NAME = 40


class TagColour(StrEnum):
    GREY = "grey"
    TEAL = "teal"
    BLUE = "blue"
    GREEN = "green"
    PURPLE = "purple"
    PINK = "pink"


class Tag(NamedTuple):
    id: int
    name: str
    colour: TagColour
    is_favourite: bool
    homes: int  # how many homes have it. A combined home counts once


class TagProblem(ValueError):
    """The user cannot make or change a tag in this way. `why` is a sentence for the user."""

    def __init__(self, why: Sentence) -> None:
        super().__init__(in_english(why))
        self.why = why


# A combined home has the tags of all its homes, under the id of the first one.
_HOME_TAGS = """SELECT DISTINCT coalesce(same_as, homes.id) AS first_id, tag_id
    FROM home_tags JOIN homes ON homes.id = home_id"""


class TagStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def all(self) -> list[Tag]:
        """The favourite first, then the other tags by name."""
        with self._database.connect() as db:
            rows = db.execute(
                f"""SELECT id, name, colour, is_favourite,
                    (SELECT count(*) FROM ({_HOME_TAGS}) WHERE tag_id = tags.id) AS homes
                FROM tags ORDER BY is_favourite DESC, name COLLATE NOCASE"""
            ).fetchall()
        return [_tag(row) for row in rows]

    def of_homes(self) -> dict[int, list[int]]:
        """The ids of the tags of each home that has any, by the id that stands for the home."""
        with self._database.connect() as db:
            rows = db.execute(f"{_HOME_TAGS} ORDER BY tag_id").fetchall()
        tags: dict[int, list[int]] = defaultdict(list)
        for row in rows:
            tags[row["first_id"]].append(row["tag_id"])
        return dict(tags)

    def homes_of(self, tag_id: int) -> list[int] | None:
        """The homes with this tag, by the id that stands for each. None when there is no such tag."""
        with self._database.connect() as db:
            if db.execute("SELECT 1 FROM tags WHERE id = ?", (tag_id,)).fetchone() is None:
                return None
            rows = db.execute(f"{_HOME_TAGS} WHERE tag_id = ?", (tag_id,)).fetchall()
        return sorted({row["first_id"] for row in rows})

    def add(self, name: str, colour: TagColour) -> Tag:
        """Raises `TagProblem` when the name is empty, too long, or taken."""
        with self._database.connect() as db:
            name = _free_name(db, name, None)
            cursor = db.execute("INSERT INTO tags (name, colour) VALUES (?, ?)", (name, colour))
            return Tag(int(cursor.lastrowid or 0), name, colour, is_favourite=False, homes=0)

    def change(self, tag_id: int, name: str, colour: TagColour) -> bool:
        """False when there is no such tag. Raises `TagProblem` for the favourite or a name that cannot be."""
        with self._database.connect() as db:
            row = db.execute("SELECT is_favourite FROM tags WHERE id = ?", (tag_id,)).fetchone()
            if row is None:
                return False
            if row["is_favourite"]:
                raise TagProblem(sentence(TextKey.ERROR_TAG_FAVOURITE_CHANGE))
            name = _free_name(db, name, tag_id)
            db.execute("UPDATE tags SET name = ?, colour = ? WHERE id = ?", (name, colour, tag_id))
            return True

    def remove(self, tag_id: int) -> None:
        """Takes the tag from all homes too. Raises `TagProblem` for the favourite."""
        with self._database.connect() as db:
            if _is_favourite(db, tag_id):
                raise TagProblem(sentence(TextKey.ERROR_TAG_FAVOURITE_DELETE))
            db.execute("DELETE FROM tags WHERE id = ?", (tag_id,))

    def put(self, home_id: int, tag_id: int) -> bool:
        """Puts the tag on the home and the homes combined with it. False when either does not exist."""
        with self._database.connect() as db:
            home = db.execute("SELECT 1 FROM homes WHERE id = ?", (home_id,)).fetchone()
            tag = db.execute("SELECT 1 FROM tags WHERE id = ?", (tag_id,)).fetchone()
            if home is None or tag is None:
                return False
            db.execute(
                "INSERT OR IGNORE INTO home_tags (home_id, tag_id) VALUES (?, ?)",
                (first_id(db, home_id), tag_id),
            )
            return True

    def take(self, home_id: int, tag_id: int) -> None:
        """Takes the tag from the home and from each home combined with it."""
        with self._database.connect() as db:
            db.execute(f"DELETE FROM home_tags WHERE tag_id = ? AND home_id IN {MEMBERS}", (tag_id, home_id))


def _tag(row: sqlite3.Row) -> Tag:
    return Tag(row["id"], row["name"], TagColour(row["colour"]), bool(row["is_favourite"]), row["homes"])


def _free_name(db: sqlite3.Connection, name: str, tag_id: int | None) -> str:
    """The name without spaces around it. Two tags cannot differ by case only."""
    name = " ".join(name.split())
    if not name:
        raise TagProblem(sentence(TextKey.ERROR_TAG_NEEDS_NAME))
    if len(name) > LONGEST_NAME:
        raise TagProblem(sentence(TextKey.ERROR_TAG_LONGEST, str(LONGEST_NAME)))
    others = db.execute("SELECT name FROM tags WHERE id IS NOT ?", (tag_id,)).fetchall()
    if any(row["name"].casefold() == name.casefold() for row in others):
        raise TagProblem(sentence(TextKey.ERROR_TAG_TAKEN, name))
    return name


def _is_favourite(db: sqlite3.Connection, tag_id: int) -> bool:
    return (
        db.execute("SELECT 1 FROM tags WHERE id = ? AND is_favourite = 1", (tag_id,)).fetchone() is not None
    )
