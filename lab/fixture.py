"""A real, synthetic pytest suite. Fixture modes exercise alternate runtime behaviour."""

import os
import sqlite3
import unicodedata

import pytest

MODE = os.environ["GW_FIXTURE_MODE"]


def key(s):
    if MODE == "strict":
        return s.lower()
    return unicodedata.normalize("NFC", s.casefold())


def lookup(rows, target):
    db = sqlite3.connect(":memory:")
    try:
        db.create_collation("catalog", lambda a, b: (key(a) > key(b)) - (key(a) < key(b)))
        db.execute("create table labels (value text collate catalog)")
        db.executemany("insert into labels values (?)", ((s,) for s in rows))
        db.execute("create index label_idx on labels (value)")
        return db.execute("select count(*) from labels where value = ?", (target,)).fetchone()[0]
    finally:
        db.close()


def test_exact():
    assert lookup(["Moon", "Moon", "Sun"], "Moon") == 2


def test_no_match():
    assert lookup(["Moon", "Sun"], "Earth") == 0


def test_casefold():
    if MODE == "minimal":
        pytest.skip("casefold backend not selected")
    assert lookup(["Straße", "STRASSE", "Sun"], "strasse") == 2


def test_accent():
    if MODE == "minimal":
        pytest.skip("unicode backend not selected")
    assert lookup(["é", "e\u0301"], "é") == 2


def test_spaces():
    assert lookup(["hey", " hey", "hey "], "hey") == 1


@pytest.mark.parametrize("sample", ["Blue", "PINE", "梨"])
def test_label(sample):
    assert lookup([sample, "blank"], sample) == 1
