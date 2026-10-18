import os

from pipeline.env import load_env


def test_reads_key_value_lines(tmp_path, monkeypatch):
    monkeypatch.delenv("DATA_GO_KR_KEY", raising=False)
    f = tmp_path / ".env"
    f.write_text("# 주석\nDATA_GO_KR_KEY=abc\n\n", encoding="utf-8")
    load_env(f)
    assert os.environ["DATA_GO_KR_KEY"] == "abc"


def test_existing_environment_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_KEY", "from-shell")
    f = tmp_path / ".env"
    f.write_text("DATA_GO_KR_KEY=from-file\n", encoding="utf-8")
    load_env(f)
    assert os.environ["DATA_GO_KR_KEY"] == "from-shell"


def test_missing_file_is_fine(tmp_path):
    load_env(tmp_path / "none.env")


def test_bom_from_windows_editor(tmp_path, monkeypatch):
    monkeypatch.delenv("DATA_GO_KR_KEY", raising=False)
    f = tmp_path / ".env"
    f.write_text("DATA_GO_KR_KEY=abc\n", encoding="utf-8-sig")
    load_env(f)
    assert os.environ["DATA_GO_KR_KEY"] == "abc"
