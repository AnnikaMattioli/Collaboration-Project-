import json

from sqlalchemy.exc import OperationalError

from app import ingest


def test_database_failure_is_safe_and_nonzero(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["app.ingest"])

    def unavailable():
        raise OperationalError("private connection details", {}, Exception("secret"))

    monkeypatch.setattr(ingest, "get_engine", unavailable)
    assert ingest.main() == 1
    output = capsys.readouterr().out
    assert json.loads(output)["error"]["code"] == "database_unavailable"
    assert "private" not in output and "secret" not in output
