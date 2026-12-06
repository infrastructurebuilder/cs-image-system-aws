# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""AWS's SSO sessions and the run: the AWS plugin reads a profile's SSO
expiry from the cache without touching the token, says what a static or
unknown profile is and how to log in; ``preflight`` groups every runtime
and S3 backend on one profile into one line and flags a session shorter
than the expected run (the operator's window counts) or expired; and an
expired session does not stop the load, the loaded tree (an overlay's
window included) reporting it.

Carried from cs-image-system-3's ``tests/test_run_scoping.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked aws-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the apply scope, scoped bakes, scoped roots, follow children) are
the core's and stay there, proven on docker and the cloud double.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from family import FixtureRun, copy_config

AWS = "aws-east2-runtime"


def _fresh_copy(tmp_path: Path) -> Path:
    """A config copy with no lineage: every image needs a bake."""
    root = copy_config(tmp_path)
    for f in ("lineage.yaml", "pins.yaml"):
        (root / "meta-state" / f).unlink(missing_ok=True)
    return root


@contextmanager
def _runs_over(tmp_path: Path, monkeypatch, root: Path) -> Iterator:
    """``make(**kw)``: a run over the copy at ``root``; every run's working
    directory is restored at the end."""
    runs: list[FixtureRun] = []

    def make(**kw) -> FixtureRun:
        run = FixtureRun(tmp_path, monkeypatch, config_root=root, **kw)
        runs.append(run)
        return run
    try:
        yield make
    finally:
        for r in runs:
            r.restore_cwd()


@pytest.fixture
def fresh(tmp_path: Path, monkeypatch):
    with _runs_over(tmp_path, monkeypatch, _fresh_copy(tmp_path)) as make:
        yield make



# ------------------------------------------------------ session lifetimes

def _aws_dir(tmp_path: Path, profile: str, start_url: str, expires: datetime | None) -> Path:
    d = tmp_path / "aws"
    (d / "sso" / "cache").mkdir(parents=True)
    (d / "config").write_text(f"[profile {profile}]\nregion = us-east-2\nsso_start_url = {start_url}\n"
                              "sso_region = us-east-1\nsso_account_id = 1\nsso_role_name = r\n\n"
                              "[profile static]\nregion = us-east-2\n")
    if expires is not None:
        key = hashlib.sha1(start_url.encode()).hexdigest()
        (d / "sso" / "cache" / f"{key}.json").write_text(json.dumps({
            "startUrl": start_url, "region": "us-east-1", "accessToken": "SECRET-NEVER-PRINTED",
            "expiresAt": expires.strftime("%Y-%m-%dT%H:%M:%SZ")}))
    return d


# aws-only (T040 carries it): AWS's own SSO cache reader.
def test_sso_expiry_is_read_from_the_cache_without_touching_the_token(tmp_path):
    from cs_image_system.aws_runtime.session import sso_expiry as aws_sso_expiry  # the plugin's reader, not the core's
    now = datetime.now(timezone.utc).replace(microsecond=0)
    d = _aws_dir(tmp_path, "noaa", "https://x.awsapps.com/start", now + timedelta(hours=8))
    exp, note = aws_sso_expiry("noaa", d)
    assert exp == now + timedelta(hours=8) and "SECRET" not in note
    expiry, why = aws_sso_expiry("static", d)
    assert expiry is None and "not an SSO profile" in why
    assert aws_sso_expiry("nobody", d)[0] is None
    d2 = _aws_dir(tmp_path / "b", "noaa", "https://y.awsapps.com/start", None)
    assert "aws sso login --profile noaa" in aws_sso_expiry("noaa", d2)[1]


# aws-only (T040 carries it): AWS's SSO session and its grouping words. The core's
# session rules are proven on the cloud double (packages/system/tests/test_cloud_double_credentials_and_sessions.py).
def test_preflight_lines_flag_a_session_shorter_than_the_expected_run(fresh, tmp_path, monkeypatch):
    from cs_image_system.engine.commands.preflight import session_lines
    run = fresh()
    now = datetime.now(timezone.utc)
    monkeypatch.setenv("CSIS_AWS_DIR", str(_aws_dir(tmp_path, "noaa", "https://x.awsapps.com/start",
                                                    now + timedelta(minutes=12))))
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    lines, blocking = session_lines(run.ctx, now)
    aws_line = next(ln for ln in lines if f"{AWS}" in ln and "(aws, s3, profile noaa)" in ln)   # the runtimes AND the s3 backends on that profile
    assert "12 min" in aws_line and "SHORTER" in aws_line
    assert blocking == [aws_line]                                # one line per SOURCE, default window 30 min
    assert aws_line.startswith("session: aws-east1, aws-east2-runtime")   # every runtime on that profile
    run.ctx.config["preflight"] = {"expected_run_minutes": 10}   # the operator's own window
    _, blocking = session_lines(run.ctx, now)
    assert blocking == []
    monkeypatch.setenv("CSIS_AWS_DIR", str(_aws_dir(tmp_path / "e", "noaa", "https://x.awsapps.com/start",
                                                    now - timedelta(minutes=1))))
    _, blocking = session_lines(run.ctx, now)
    assert blocking and "EXPIRED" in blocking[0]
    assert not any("SECRET" in ln for ln in lines)


# aws-only (T040 carries it): AWS's SSO session over the loaded tree. The core's
# rule is proven on the cloud double (packages/system/tests/test_cloud_double_credentials_and_sessions.py).
def test_an_expired_session_does_not_stop_the_load_and_the_loaded_tree_reports_it(tmp_path, monkeypatch):
    """The load reaches no cloud (the runtimes' networking is
    adopted from meta-state/runtime-facts.yaml), so the sessions are read
    over the LOADED configuration -- an expired one included -- and an
    overlay's `preflight.expected_run_minutes` counts because the overlay
    was loaded with the tree."""
    from family import load_context, stub_environment

    from cs_image_system.engine.commands.preflight import session_readiness
    stub_environment(monkeypatch)
    root = copy_config(tmp_path)
    now = datetime.now(timezone.utc)
    monkeypatch.setenv("CSIS_AWS_DIR", str(_aws_dir(tmp_path, "noaa", "https://x.awsapps.com/start",
                                                    now - timedelta(minutes=5))))
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    ctx = load_context(root)                                     # loads: nothing asked the cloud
    lines, _, expired, blocking, _ = session_readiness(ctx, now)
    assert any(ln.startswith("session: aws-east1, aws-east2-runtime") and "EXPIRED" in ln for ln in lines)
    assert expired and expired == blocking[:1]
    overlay = tmp_path / "pre.yaml"
    overlay.write_text("config:\n  preflight:\n    expected_run_minutes: 100000\n")
    monkeypatch.setenv("CSIS_AWS_DIR", str(_aws_dir(tmp_path / "f", "noaa", "https://x.awsapps.com/start",
                                                    now + timedelta(hours=8))))
    lines, _, expired, blocking, _ = session_readiness(load_context(root, overlays=[overlay]), now)
    assert not expired and blocking and "SHORTER" in blocking[0] and "100000 min" in blocking[0]
