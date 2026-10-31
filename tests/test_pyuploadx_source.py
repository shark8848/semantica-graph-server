from __future__ import annotations

from pathlib import Path

import pytest

from graph_engine.adapters import pyuploadx_source
from graph_engine.config import Settings
from graph_engine.errors import InvalidParamsError


class _Client:
    def __init__(self, payload: bytes, status: int = 0) -> None:
        self.payload = payload
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def download(self, file_id: str, destination: str) -> None:
        if self.status:
            exc = RuntimeError("download failed")
            exc.status_code = self.status  # type: ignore[attr-defined]
            raise exc
        Path(destination).write_bytes(self.payload)


def _settings(**overrides) -> Settings:
    values = {
        "pyuploadx_api_key": "key",
        "pyuploadx_base_url": "http://upload.test",
        "graph_source_max_bytes": 1024,
    }
    values.update(overrides)
    return Settings(**values)


def test_download_text_reads_utf8_sig_and_removes_temp_file(monkeypatch) -> None:
    monkeypatch.setattr(
        pyuploadx_source,
        "_build_client",
        lambda _settings: _Client("# 标题\n\n正文".encode("utf-8-sig")),
    )
    assert pyuploadx_source.download_text("file-1", _settings()) == "# 标题\n\n正文"


@pytest.mark.parametrize("status", [404, 410])
def test_download_text_maps_missing_file(status: int, monkeypatch) -> None:
    monkeypatch.setattr(
        pyuploadx_source, "_build_client", lambda _settings: _Client(b"", status=status)
    )
    with pytest.raises(InvalidParamsError) as exc:
        pyuploadx_source.download_text("file-1", _settings())
    assert exc.value.field == "fileId"


def test_download_text_rejects_empty_and_oversized_files(monkeypatch) -> None:
    monkeypatch.setattr(
        pyuploadx_source, "_build_client", lambda _settings: _Client(b"")
    )
    with pytest.raises(InvalidParamsError):
        pyuploadx_source.download_text("file-1", _settings())

    monkeypatch.setattr(
        pyuploadx_source, "_build_client", lambda _settings: _Client(b"x" * 1025)
    )
    with pytest.raises(InvalidParamsError):
        pyuploadx_source.download_text("file-1", _settings())
