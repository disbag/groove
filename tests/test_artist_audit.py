from contextlib import nullcontext
from unittest.mock import Mock, call

from pipeline.artist_audit import run


def test_audit_covers_archive_and_resumes_after_transient_error(tmp_path):
    conn = Mock()
    conn.transaction.side_effect = nullcontext
    conn.execute.return_value.fetchall.return_value = [
        {"id": 1, "artist_display": "A And B"},
        {"id": -2, "artist_display": "A Featuring C"},
        {"id": 3, "artist_display": "D"},
        {"id": 4, "artist_display": "E"},
    ]
    discogs = Mock()
    discogs.master.side_effect = [
        {"artists": [{"name": "A", "join": "And"}, {"name": "B"}]},
        None,
        RuntimeError("temporary error"),
        {"artists": [{"name": "E"}]},
    ]
    discogs.release.return_value = {"artists": [{"name": "A", "join": "Featuring"}, {"name": "C"}]}
    output = tmp_path / "credits.sqlite3"

    assert run(conn, discogs, output) == {
        "total": 4, "verified": 2, "multiple": 1, "missing": 1, "errors": 1, "pending": 1,
    }
    assert run(conn, discogs, output) == {
        "total": 4, "verified": 3, "multiple": 1, "missing": 1, "errors": 0, "pending": 0,
    }
    assert discogs.master.call_args_list == [call(1), call(3), call(4), call(4)]
    discogs.release.assert_called_once_with(2)
