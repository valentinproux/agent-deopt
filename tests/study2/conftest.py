import pytest

from deopt.study2.sample import draw


@pytest.fixture(scope="session")
def tuning():
    return draw("tuning")


@pytest.fixture(scope="session")
def test_sample():
    return draw("test")


@pytest.fixture(autouse=True)
def in_empty_folder(tmp_path, monkeypatch):
    """Reports and the ledger are written relative to the current folder."""
    monkeypatch.chdir(tmp_path)
