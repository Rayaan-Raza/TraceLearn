"""The PCH cache never builds under a file-size limit too small for a .gch (docs/CLASSROOM_SIM.md)."""
import os

import pytest

resource = pytest.importorskip("resource")
pch = pytest.importorskip("sandbox_runner.pch")


@pytest.fixture
def small_fsize():
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024, hard))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))


def test_no_build_under_small_file_size_limit(tmp_path, monkeypatch, small_fsize):
    monkeypatch.setattr(pch, "CACHE_ROOT", str(tmp_path))
    monkeypatch.setattr(pch.subprocess, "run", lambda *a, **k: pytest.fail("must not start a compile"))
    assert pch.pch_include_dir("c++17", ["-O2"]) is None
    assert not list(tmp_path.iterdir())


def test_existing_pch_still_used_under_small_limit(tmp_path, monkeypatch, small_fsize):
    monkeypatch.setattr(pch, "CACHE_ROOT", str(tmp_path))
    key = pch.hashlib.sha256(repr(("c++17", ["-O2"])).encode()).hexdigest()[:16]
    gch = tmp_path / key / "bits" / "stdc++.h.gch"
    gch.parent.mkdir(parents=True)
    gch.write_bytes(b"x")
    assert pch.pch_include_dir("c++17", ["-O2"]) == os.path.join(str(tmp_path), key)
