import asyncio
from pathlib import Path

import pytest

from app.tools.base import ToolContext, ToolError, assert_public_url, human_size, safe_path
from app.tools.builtin import BY_NAME


def ctx(tmp_path: Path) -> ToolContext:
    return ToolContext(task_id="T", workdir=tmp_path)


def test_safe_path_blocks_escape(tmp_path):
    assert safe_path(tmp_path, "a/b.txt") == (tmp_path / "a/b.txt").resolve()
    with pytest.raises(ToolError):
        safe_path(tmp_path, "../x")
    assert safe_path(tmp_path, "/etc/passwd") == (tmp_path / "etc/passwd").resolve()  # absolute is re-rooted


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://localhost:8000", "file:///etc/passwd", "http://169.254.169.254/latest"])
def test_ssrf_guard(url):
    with pytest.raises(ToolError):
        assert_public_url(url)


def test_human_size():
    assert human_size(512) == "512 B"
    assert human_size(2048) == "2.0 KB"
    assert human_size(18 * 1024) == "18 KB"


def test_python_runs_isolated_with_timeout(tmp_path, monkeypatch):
    from app import config

    monkeypatch.setattr(config.settings.__class__, "python_timeout", property(lambda self: 1.0), raising=False)
    res = asyncio.run(BY_NAME["run_python"].run({"code": "open('out.txt','w').write('hi'); print(6*7)"}, ctx(tmp_path)))
    assert res.ok and "42" in res.output and res.artifacts == ["out.txt"]
    with pytest.raises(ToolError):
        asyncio.run(BY_NAME["run_python"].run({"code": "import time; time.sleep(5)"}, ctx(tmp_path)))


def test_write_then_read(tmp_path):
    asyncio.run(BY_NAME["write_file"].run({"path": "notes/a.md", "content": "# hi"}, ctx(tmp_path)))
    res = asyncio.run(BY_NAME["read_file"].run({"path": "notes/a.md"}, ctx(tmp_path)))
    assert res.output == "# hi"
