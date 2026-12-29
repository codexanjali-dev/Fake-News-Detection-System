import sqlite3

import pytest

from fnd.factcheck_index import build_index


def test_streaming_index_rolls_back_if_feed_is_interrupted(tmp_path):
    db = tmp_path / "factcheck.db"
    original = {"@type": "ClaimReview", "claimReviewed": "First claim"}
    assert build_index(iter([original]), db) == 1

    def interrupted_feed():
        yield {"@type": "ClaimReview", "claimReviewed": "Different claim"}
        raise ValueError("invalid feed")

    with pytest.raises(ValueError, match="invalid feed"):
        build_index(interrupted_feed(), db)

    with sqlite3.connect(db) as connection:
        rows = connection.execute("SELECT text FROM claim_reviews").fetchall()
    assert rows == [("First claim",)]


def test_load_feed_flattens_list_items_from_ijson(tmp_path, monkeypatch):
    import importlib.util
    import sys
    import types
    from pathlib import Path

    script = Path(__file__).resolve().parent.parent / "scripts" / "build_factcheck_db.py"
    spec = importlib.util.spec_from_file_location("build_factcheck_db_test", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    items = [
        {"@type": "ClaimReview", "claimReviewed": "First claim"},
        {"@type": "ClaimReview", "claimReviewed": "Second claim"},
    ]
    fake_ijson = types.SimpleNamespace(items=lambda _handle, _path: iter([items]))
    monkeypatch.setitem(sys.modules, "ijson", fake_ijson)
    feed_path = tmp_path / "feed.json"
    feed_path.write_text("{}", encoding="utf-8")

    assert list(module._load_feed(feed_path)) == [
        {"@type": "ClaimReview", "claimReviewed": "First claim"},
        {"@type": "ClaimReview", "claimReviewed": "Second claim"},
    ]
