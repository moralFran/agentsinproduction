

# --- V08 adaptation: the regression test of the fix (#3023, 2956993e) copied verbatim; the fix file imports uv_ca_warning (added by #3021), absent here
import certifi  # noqa: E402
from packaging.version import Version  # noqa: E402


def test_virtualenv_host_call_ignores_target_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # virtualenv runs on the host Python, so target settings like PYTHON_GIL=0 must not leak in
    calls: list[dict[str, str] | None] = []
    monkeypatch.setattr(
        cibuildwheel.venv, "_ensure_virtualenv", lambda _: (tmp_path / "v.pyz", Version("21.0"))
    )
    monkeypatch.setattr(cibuildwheel.venv, "call", lambda *_, env=None: calls.append(env))

    venv_env = virtualenv(
        "3.9",
        Path(sys.executable),
        tmp_path / "venv",
        None,
        use_uv=False,
        env={"PATH": "", "PYTHON_GIL": "0"},
        pip_version="26.0.1",
    )

    assert venv_env["PYTHON_GIL"] == "0"
    assert venv_env["PIP_CERT"] == certifi.where()
    assert calls == [None]
