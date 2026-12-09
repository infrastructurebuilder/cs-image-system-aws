# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""A release whose `just full-test` fails is not published: nothing is built,
uploaded, committed, tagged or pushed, and the bump is left uncommitted with
the way to put the manifests and the lock back named (cs-image-system-3
specification 007, US4 acceptance scenario 2, FR-011).

The script is the only gate: the Publish workflow publishes any `v*` tag
pushed, so a tag the script did not refuse would be published. The script
runs for real here, its every command answered by a stand-in that records
it and fails `just full-test`; nothing reaches the network or the checkout.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "release"
FULL_TEST = ["just", "full-test"]


def _release():
    loader = importlib.machinery.SourceFileLoader("family_release_gate", str(SCRIPT))
    spec = importlib.util.spec_from_loader("family_release_gate", loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_a_failing_full_test_stops_the_release_before_anything_is_built_or_kept(monkeypatch, capsys):
    release = _release()
    asked: list[list[str]] = []

    def run(cmd, **kw):
        cmd = [str(c) for c in cmd]
        asked.append(cmd)
        out = {"current_version": "0.2.0\n", "new_version": "0.2.1\n"}.get(cmd[-1], "")
        if "--floors" in cmd:
            out = "cs-image-system==0.1.19\n"
        return subprocess.CompletedProcess(cmd, 1 if cmd == FULL_TEST else 0, out, "")

    monkeypatch.setattr(release, "subprocess", SimpleNamespace(run=run))
    monkeypatch.setattr(release, "shutil", SimpleNamespace(rmtree=lambda path, **kw: asked.append(["rmtree", str(path)])))
    monkeypatch.setattr(release, "held", lambda version, index, fetch=None: [])     # free on both indexes
    monkeypatch.setenv("UV_PUBLISH_TOKEN", "stand-in")      # an upload is possible, and still none is made

    assert release.main(["patch", "test", "no"]) == 1

    bump = asked.index(["uv", "run", "--no-sync", "bump-my-version", "bump", "--new-version", "0.2.1"])
    gate = asked.index(FULL_TEST)
    # the gate runs on the bumped manifests and the lock upgraded to the newest releases, installed
    assert bump < asked.index(["just", "lock-upgrade"]) < asked.index(["just", "init"]) < gate
    assert asked[gate + 1:] == []                            # nothing after it: no build, upload, commit or tag
    for cmd in asked:
        assert cmd[0] != "rmtree"                            # the last build's dist/ is left alone
        assert cmd[:2] not in (["uv", "build"], ["uv", "publish"], ["git", "commit"], ["git", "push"])
        assert not (cmd[:2] == ["git", "tag"] and "-a" in cmd)
    said = capsys.readouterr().out
    for put_back in ("pyproject.toml", "packages/*/pyproject.toml", "uv.lock"):   # the manifests and the lock
        assert put_back in said
