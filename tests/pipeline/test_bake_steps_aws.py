# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""An AWS bake waits for Systems Manager: the AWS runtime's settle, emitted
at the head of every bake on it, waits while the account's Systems Manager
runs a document or the agent's own updater, never judges a machine that only
just booted, is short on a quiet machine and does not find itself; the
fixture's amazon-ebs builds carry it; and the AWS starter's base bake
installs the package its base test asks for.

Carried from cs-image-system-3's ``tests/test_bake_steps.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the step runner, the settle every bake writes, the emission on
docker and the cloud double, the starters' base-test lists) are the core's
and stay there. The emission case reads its builds from a run of this
family's fixture instead of the docker and cloud-double tree it read there.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest
from family import (
    FixtureRun,
    copy_config,
    copy_example,
    drive_lifecycles,
    load_context,
    stub_environment,
    stub_networks_from,
)

# --------------------------------------------- the AWS runtime's fleet wait

def _shims(tmp_path: Path, scripts: dict[str, str]) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for name, body in scripts.items():
        path = bin_dir / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)
    return bin_dir


def _aws_settle(tmp_path: Path, monkeypatch) -> list[str]:
    stub_environment(monkeypatch)
    ctx = load_context(copy_config(tmp_path), dry_run=True)
    rtb = ctx.runtime_builders["aws-east2-runtime"]
    return rtb.bake_settle_commands("rhel")


def _run_settle(tmp_path: Path, commands: list[str], *, uptime: str, worker_leaves_after: int | None,
                worker: str = "/usr/bin/ssm-document-worker\0abc-123\0") -> tuple[subprocess.CompletedProcess[str], int]:
    """The emitted loop against a stand-in /proc. `sleep` is a shim that counts
    its calls and takes the worker away after `worker_leaves_after` of them."""
    proc = tmp_path / "proc"
    (proc / "4242").mkdir(parents=True)
    (proc / "uptime").write_text(uptime)
    (proc / "1").mkdir()
    (proc / "1" / "cmdline").write_bytes(b"/usr/lib/systemd/systemd\0")
    if worker_leaves_after is not None:
        (proc / "4242" / "cmdline").write_bytes(worker.encode())
    sleeps = tmp_path / "sleeps"
    gone = "9999" if worker_leaves_after is None else str(worker_leaves_after)
    bin_dir = _shims(tmp_path, {
        "sudo": 'exec "$@"\n',
        "sleep": f'echo x >> {sleeps}\n[ "$(wc -l < {sleeps})" -ge {gone} ] && rm -f {proc}/4242/cmdline\nexit 0\n',
    })
    script = "\n".join(commands).replace("/proc/", f"{proc}/")
    done = subprocess.run(["sh", "-e", "-c", script], capture_output=True, text=True, timeout=60,
                          env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"})
    return done, (sleeps.read_text().count("x") if sleeps.is_file() else 0)


def test_the_aws_settle_waits_while_systems_manager_runs_a_document(tmp_path: Path, monkeypatch):
    """A document worker is on the machine for five checks, then gone: the
    bake goes on three quiet checks later, and says how long it waited."""
    done, sleeps = _run_settle(tmp_path, _aws_settle(tmp_path, monkeypatch), uptime="200.00 150.00\n",
                               worker_leaves_after=5)
    assert done.returncode == 0, done.stderr
    assert sleeps == 8, "five busy checks, then three quiet ones"
    assert "waited 80 seconds" in done.stdout


def test_the_aws_settle_sees_the_agents_own_updater_too(tmp_path: Path, monkeypatch):
    done, sleeps = _run_settle(tmp_path, _aws_settle(tmp_path, monkeypatch), uptime="200.00 150.00\n",
                               worker_leaves_after=2,
                               worker="/var/lib/amazon/ssm/update/amazon-ssm-agent-updater/3.3.1/updater\0-update\0")
    assert done.returncode == 0 and sleeps == 5, done.stdout + done.stderr


def test_the_aws_settle_does_not_judge_a_machine_that_only_just_booted(tmp_path: Path, monkeypatch):
    """The associations start about forty seconds after launch: a machine
    younger than the minimum age is never called quiet. (The stand-in clock
    does not move, so the wait runs to its bound and says so.)"""
    done, sleeps = _run_settle(tmp_path, _aws_settle(tmp_path, monkeypatch), uptime="20.00 5.00\n",
                               worker_leaves_after=None)
    assert done.returncode == 0, done.stderr
    assert sleeps == 60, "the whole bound, ten seconds at a time"
    assert "after 600 seconds" in done.stdout and "going on" in done.stdout


def test_the_aws_settle_is_short_on_a_quiet_machine_and_does_not_find_itself(tmp_path: Path, monkeypatch):
    """No worker, old enough: three checks. The search's own command line
    carries the pattern and must not count as a worker."""
    commands = _aws_settle(tmp_path, monkeypatch)
    done, sleeps = _run_settle(tmp_path, commands, uptime="200.00 150.00\n", worker_leaves_after=None)
    assert done.returncode == 0 and sleeps == 3, done.stdout + done.stderr
    pattern = re.search(r"grep -Eaqs '([^']+)'", "\n".join(commands))
    assert pattern, "the loop searches the process list"
    assert not re.search(pattern.group(1), "\n".join(commands)), "the pattern does not match its own text"



# ------------------------------------------------------------- the emission

@pytest.fixture
def builds(tmp_path: Path, monkeypatch) -> dict[str, str]:
    """Every build block a bake of this family's fixture emits (its
    amazon-ebs bakes, base and instance alike)."""
    run = FixtureRun(tmp_path, monkeypatch, config_root=copy_config(tmp_path))
    try:
        assert run.run(["base-image", "instance-image"], apply=False).ok
        out = {str(p.relative_to(run.generated)): p.read_text() for p in run.generated.rglob("*-build.pkr.hcl")}
    finally:
        run.restore_cwd()
    assert out
    return out


def _provisioners(text: str) -> list[tuple[str, str]]:
    """(comment, block) for every shell provisioner, in order."""
    found = []
    for m in re.finditer(r'^[ \t]*provisioner "shell" \{\n(.*?)^[ \t]*\}\n', text, re.S | re.M):
        before = text[:m.start()].rstrip("\n").splitlines()
        comment = before[-1].strip() if before and before[-1].strip().startswith("#") else ""
        found.append((comment, m.group(1)))
    return found


def test_the_aws_bakes_wait_for_systems_manager(builds: dict[str, str]):
    """AWS-only (specification 007): the AWS runtime's own settle."""
    aws = "".join(t for p, t in builds.items() if "pckr-ebs-ans" in p)
    assert aws
    assert "Systems Manager" in aws and "ssm-document-work[e]r" in aws



# ------------------------------------------------------------- the starters

STARTER_BASE_PACKAGES = {
    "standard-aws": ["scaleft-server-tools"],        # what `identity_types: [okta]` bakes in
    "standard-aws-posix": ["amazon-ssm-agent"],      # what `session_mechanism: ssm` bakes in
}

#: the AWS starters whose words this repository's installed plugins all register: standard-aws also
#: declares the Okta identity plugin's words (cs-image-system-okta), which no environment here installs
STARTERS_RENDERED_HERE = ["standard-aws-posix"]


@pytest.mark.parametrize("starter", STARTERS_RENDERED_HERE)
def test_the_base_bake_itself_installs_what_the_starters_base_test_asserts(starter: str, tmp_path: Path, monkeypatch):
    """Not a list in a test alone: the emitted base bake of the starter has a
    step that installs the package its verification then asks for.

    AWS-only (specification 007): it renders the AWS starters."""
    stub_environment(monkeypatch)
    root = copy_example(tmp_path, starter)
    stub_networks_from(monkeypatch, root)
    cwd = os.getcwd()
    try:
        ctx = load_context(root, dry_run=True)
        assert drive_lifecycles(ctx, ["base-image"], apply=False).ok
        text = "".join(p.read_text() for p in (root / "generated").rglob("*-build.pkr.hcl") if "base-image" in str(p))
    finally:
        os.chdir(cwd)
    package = STARTER_BASE_PACKAGES[starter][0]
    blocks = _provisioners(text)
    verify = [b for c, b in blocks if "in-bake verification" in c]
    installs = [b for c, b in blocks if "in-bake verification" not in c and re.search(r"\b(yum|dnf) install\b", b)]
    assert verify and f"rpm -q {package}" in verify[0], "the verification asks for the package"
    assert any(package in b for b in installs), f"no step of the base bake installs {package}"
