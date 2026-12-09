# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""scripts/installable: can what was just published be installed now? (cs-image-system-google-cloud specification 001)

A stand-in `uv` on the PATH records its arguments and answers each
`uv pip install` as the test tells it; `uv run ... python <script>` runs the
script itself, and every other call (`uv lock`, `uv sync`) is only recorded.
Nothing here reaches an index. Held: the question's form, its four answers
told apart, the wait's two yes answers in a row, its bound and its refusal at
once, and the recipes and the release that wait before they lock, sync or say
a release is published.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "installable"
JUST = shutil.which("just")
FAMILY = [f"cs-image-system-aws-{p}-plugin==0.2.1" for p in ("runtime", "tofu-ebs-instance", "state")]

STAND_IN = r"""#!{python}
import json, os, subprocess, sys
argv = sys.argv[1:]
target = argv[argv.index("--target") + 1] if "--target" in argv else None
with open(os.environ["UV_STUB_LOG"], "a") as log:
    log.write(json.dumps({{"argv": argv, "target_existed": bool(target) and os.path.isdir(target)}}) + "\n")
if argv[:1] == ["run"]:
    rest = argv[argv.index("python") + 1:]
    if os.environ.get("UV_STUB_WAIT") and "--wait" in rest and os.environ.get("UV_STUB_WAIT_IF", "--wait") in rest:
        rest[rest.index("--wait") + 1] = os.environ["UV_STUB_WAIT"]
    sys.exit(subprocess.run([sys.executable, *rest]).returncode)
if argv[:2] == ["pip", "install"]:
    answers = json.load(open(os.environ["UV_STUB_ANSWERS"]))
    count = os.environ["UV_STUB_ANSWERS"] + ".n"
    n = int(open(count).read()) if os.path.exists(count) else 0
    open(count, "w").write(str(n + 1))
    rc, says = answers[min(n, len(answers) - 1)]
    sys.stderr.write(says)
    sys.exit(rc)
"""

YES = (0, "")
RESOLVER_NO = (1, """Using CPython 3.13.0 interpreter at: /x/python
error: No solution found when resolving dependencies
  cause: Because there is no version of {req} and you require {req}, we can conclude that your requirements are unsatisfiable.
""")
LISTED_NOT_FETCHABLE = (1, """error: Failed to fetch: `https://test-files.pythonhosted.org/packages/x-1-py3-none-any.whl`
  cause: HTTP status client error (404 Not Found) for url (https://test-files.pythonhosted.org/packages/x-1-py3-none-any.whl)
""")
UNREACHABLE = (2, """error: Request failed after 3 retries in 11.0s
  cause: Failed to fetch: `https://test.pypi.org/simple/x/`
  cause: error sending request for url (https://test.pypi.org/simple/x/)
  cause: tcp connect error
""")
CANNOT_PARSE = (2, """error: Failed to parse: `x=1`
  cause: no such comparison operator "=", must be one of ~= == != <= >= < > ===
""")


def no(req: str) -> tuple[int, str]:
    return RESOLVER_NO[0], RESOLVER_NO[1].format(req=req)


def _env(tmp_path: Path, answers: list[tuple[int, str]], **extra: str) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    uv = bin_dir / "uv"
    uv.write_text(STAND_IN.format(python=sys.executable))
    uv.chmod(0o755)
    (tmp_path / "answers.json").write_text(json.dumps(answers or [YES]))
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "UV_STUB_LOG": str(tmp_path / "uv.log"),
            "UV_STUB_ANSWERS": str(tmp_path / "answers.json"), "INSTALLABLE_INTERVAL": "0", **extra}


def _calls(tmp_path: Path) -> list[dict[str, Any]]:
    log = tmp_path / "uv.log"
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def _asks(tmp_path: Path) -> list[list[str]]:
    return [c["argv"] for c in _calls(tmp_path) if c["argv"][:2] == ["pip", "install"]]


def _run(tmp_path: Path, *args: str, answers: Sequence[tuple[int, str]] = (), script: Path = SCRIPT,
         **extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *args], env=_env(tmp_path, list(answers), **extra),
                          capture_output=True, text=True, cwd=tmp_path, timeout=60)


def _just(tmp_path: Path, *args: str, answers: Sequence[tuple[int, str]] = (), **extra: str) -> subprocess.CompletedProcess[str]:
    assert JUST, "just is not on PATH"
    return subprocess.run([JUST, "--justfile", str(REPO / "Justfile"), "--working-directory", str(REPO), *args],
                          env=_env(tmp_path, list(answers), **extra), capture_output=True, text=True, timeout=120)


def _after(argv: list[str], flag: str) -> str:
    return argv[argv.index(flag) + 1]


# -- the question (T003) ----------------------------------------------------------------------------------------

def test_the_question_asks_uv_afresh_with_the_release_index_form_and_installs_nothing(tmp_path):
    done = _run(tmp_path, "x==1")
    assert done.returncode == 0, done.stderr
    [argv] = _asks(tmp_path)
    assert argv[:3] == ["pip", "install", "--dry-run"]
    assert {"--refresh", "--no-cache"} <= set(argv)
    assert _after(argv, "--color") == "never"
    assert _after(argv, "--index-url") == "https://test.pypi.org/simple/"
    assert _after(argv, "--extra-index-url") == "https://pypi.org/simple/"
    assert _after(argv, "--index-strategy") == "unsafe-first-match"
    target = Path(_after(argv, "--target"))
    assert _calls(tmp_path)[0]["target_existed"] and not target.exists()      # a scratch target, gone afterwards
    assert REPO not in target.parents
    assert argv[-1] == "x==1"


@pytest.mark.parametrize("answer", [no("cs-image-system-kit==9.9.9"), LISTED_NOT_FETCHABLE])
def test_the_resolvers_no_or_a_file_not_yet_served_is_not_yet(tmp_path, answer):
    done = _run(tmp_path, "cs-image-system-kit==9.9.9", answers=[answer])
    assert done.returncode == 1
    assert len(_asks(tmp_path)) == 1
    said = done.stdout + done.stderr
    assert ("cs-image-system-kit==9.9.9" if answer[1].count("No solution") else "404") in said
    assert "Using CPython" not in said                                         # the reason, not uv's chatter


def test_an_index_that_cannot_be_reached_is_told_apart(tmp_path):
    done = _run(tmp_path, "x==1", answers=[UNREACHABLE])
    assert done.returncode == 2
    assert "test.pypi.org" in done.stdout + done.stderr


def test_a_question_uv_refuses_is_refused_not_waited_on(tmp_path):
    done = _run(tmp_path, "x=1", answers=[CANNOT_PARSE])
    assert done.returncode == 3
    assert "comparison operator" in done.stderr


@pytest.mark.parametrize("args", [(), ("--wait", "10"), ("--wait",), ("--wait", "soon", "x==1")])
def test_no_requirement_or_no_bound_asks_nothing(tmp_path, args):
    assert _run(tmp_path, *args).returncode == 3
    assert _asks(tmp_path) == []


# -- the wait (T003) --------------------------------------------------------------------------------------------

def test_the_wait_ends_on_two_yes_answers_in_a_row(tmp_path):
    done = _run(tmp_path, "--wait", "10", "x==1", answers=[no("x==1"), YES, no("x==1"), YES, YES, no("x==1")])
    assert done.returncode == 0, done.stdout + done.stderr
    assert len(_asks(tmp_path)) == 5
    assert "x==1" in done.stdout.splitlines()[-1]                             # it says what it waited for


def test_the_wait_says_a_line_only_when_the_reason_changes(tmp_path):
    a, b = "cs-image-system-aaa==1", "cs-image-system-bbb==1"
    done = _run(tmp_path, "--wait", "10", a, b, answers=[no(a), no(a), no(a), no(b), YES, YES])
    assert done.returncode == 0
    lines = done.stdout.splitlines()
    assert sum(f"of {a}" in line for line in lines) == 1
    assert sum(f"of {b}" in line for line in lines) == 1


@pytest.mark.parametrize(("answer", "named"), [(no("cs-image-system-aaa==1"), "cs-image-system-aaa==1"), (YES, "x==1")])
def test_at_its_bound_the_wait_stops_naming_the_last_reason(tmp_path, answer, named):
    done = _run(tmp_path, "--wait", "0", "x==1", answers=[answer])
    assert done.returncode == 1                                                # one yes is not two in a row
    assert len(_asks(tmp_path)) == 1
    assert named in done.stdout.splitlines()[-1]


def test_at_its_bound_a_silent_index_is_named(tmp_path):
    done = _run(tmp_path, "--wait", "0", "x==1", answers=[UNREACHABLE])
    assert done.returncode == 1
    assert "test.pypi.org" in done.stdout.splitlines()[-1]


def test_the_wait_stops_at_once_on_a_refusal(tmp_path):
    done = _run(tmp_path, "--wait", "10", "x=1", answers=[no("x=1"), CANNOT_PARSE, YES])
    assert done.returncode == 3
    assert len(_asks(tmp_path)) == 2


@pytest.mark.parametrize("interval", ["-1", "1e3", "thirty"])
def test_an_interval_that_is_not_a_plain_number_asks_nothing(tmp_path, interval):
    assert _run(tmp_path, "--wait", "10", "x==1", INSTALLABLE_INTERVAL=interval).returncode == 3
    assert _asks(tmp_path) == []


# -- the floors and the locks (T006) ----------------------------------------------------------------------------

def test_the_floors_are_the_root_manifests_lower_bounds_on_the_system(tmp_path):
    (tmp_path / "scripts").mkdir()
    shutil.copy(SCRIPT, tmp_path / "scripts" / "installable")
    (tmp_path / "pyproject.toml").write_text("""
[project]
name = "w"
dependencies = ["cs-image-system-contract>=0.5"]
[dependency-groups]
dev = ["cs-image-system-aws-runtime-plugin[test]", "cs-image-system-system[testing]>=0.1.17.dev1,<0.2",
       "Cs_Image_System.Kit >= 0.2.5 ; python_version >= '3.13'", "pytest>=8.3", "cs-image-system-contract>=0.5",
       {include-group = "pins"}]
pins = ["cs-image-system-engine<0.2,>=0.1.17.dev1"]
""")
    done = _run(tmp_path, "--floors", script=tmp_path / "scripts" / "installable")
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["cs-image-system-contract==0.5", "cs-image-system-system==0.1.17.dev1",
                                   "cs-image-system-kit==0.2.5", "cs-image-system-engine==0.1.17.dev1"]
    done = _run(tmp_path, "--ranges", script=tmp_path / "scripts" / "installable")
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["cs-image-system-contract>=0.5", "cs-image-system-system>=0.1.17.dev1,<0.2",
                                   "cs-image-system-kit>=0.2.5", "cs-image-system-engine<0.2,>=0.1.17.dev1"]
    assert _asks(tmp_path) == []


def _floors(tmp_path: Path) -> list[str]:
    """The real manifest's floors, as the script reads them (never restated here)."""
    (tmp_path / "floors").mkdir()
    floors = _run(tmp_path / "floors", "--floors").stdout.split()
    assert floors and all(f.startswith("cs-image-system-") and "==" in f for f in floors)
    return floors


def test_lock_waits_for_the_floors_before_it_locks(tmp_path):
    recipe, then = "lock", ["lock"]
    done = _just(tmp_path, recipe)
    assert done.returncode == 0, done.stdout + done.stderr
    argvs = [c["argv"] for c in _calls(tmp_path)]
    waits = [a for a in argvs if a[:1] == ["run"] and "--wait" in a]
    assert [_after(w, "--wait") for w in waits] == ["10"]
    asks, floors = _asks(tmp_path), _floors(tmp_path)
    assert len(asks) == 2 and all(a[-len(floors):] == floors for a in asks)
    assert argvs[-1] == then                                                   # after the asks, last
    assert argvs.index(waits[0]) < argvs.index(asks[-1]) < len(argvs) - 1


@pytest.mark.parametrize(("recipe", "then"), [("lock", "lock"), ("lock-upgrade", "lock"), ("init", "sync")])
def test_the_recipe_neither_locks_nor_syncs_when_the_wait_fails(tmp_path, recipe, then):
    done = _just(tmp_path, recipe, answers=[no("cs-image-system-system==0.1.17.dev1")], UV_STUB_WAIT="0")
    assert done.returncode != 0
    assert not [c for c in _calls(tmp_path) if c["argv"][:1] == [then]]


def test_the_lock_names_its_testpypi_packages_at_their_locked_versions(tmp_path):
    (tmp_path / "scripts").mkdir()
    shutil.copy(SCRIPT, tmp_path / "scripts" / "installable")
    (tmp_path / "pyproject.toml").write_text("""
[[tool.uv.index]]
name = "testpypi"
url = "https://test.pypi.org/simple/"
[[tool.uv.index]]
name = "pypi"
url = "https://pypi.org/simple/"
""")
    (tmp_path / "uv.lock").write_text("""
version = 1
[[package]]
name = "cs-image-system-system"
version = "0.1.18.dev2"
source = { registry = "https://test.pypi.org/simple/" }
[[package]]
name = "pytest"
version = "8.3.0"
source = { registry = "https://pypi.org/simple/" }
[[package]]
name = "cs-image-system-aws-runtime-plugin"
version = "0.2.0"
source = { editable = "packages/aws-runtime-plugin" }
[[package]]
name = "cs-image-system-contract"
version = "0.5.4"
source = { registry = "https://test.pypi.org/simple/" }
""")
    done = _run(tmp_path, "--locked", script=tmp_path / "scripts" / "installable")
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["cs-image-system-system==0.1.18.dev2", "cs-image-system-contract==0.5.4"]


def test_no_deps_is_passed_through_to_the_question_and_the_wait(tmp_path):
    assert _run(tmp_path, "--no-deps", "x==1").returncode == 0
    assert _run(tmp_path, "--wait", "10", "--no-deps", "x==1", "y==2").returncode == 0
    asks = _asks(tmp_path)
    assert len(asks) == 3 and all("--no-deps" in a for a in asks)
    assert asks[0][-1] == "x==1" and asks[-1][-2:] == ["x==1", "y==2"]


def _locked(tmp_path: Path) -> list[str]:
    """The real lock's TestPyPI packages, as the script reads them (never restated here)."""
    (tmp_path / "locked").mkdir()
    locked = _run(tmp_path / "locked", "--locked").stdout.split()
    assert locked and all("==" in r for r in locked)
    return locked


def test_init_waits_for_what_the_lock_names_not_the_floors_then_syncs(tmp_path):
    done = _just(tmp_path, "init")
    assert done.returncode == 0, done.stdout + done.stderr
    argvs = [c["argv"] for c in _calls(tmp_path)]
    assert [_after(w, "--wait") for w in argvs if w[:1] == ["run"] and "--wait" in w] == ["10"]
    assert not [a for a in argvs if a[:1] == ["run"] and "--floors" in a]
    asks, locked = _asks(tmp_path), _locked(tmp_path)
    assert len(asks) == 2 and all(a[-len(locked):] == locked and "--no-deps" in a for a in asks)
    assert argvs[-1] == ["sync", "--locked", "--all-extras"]


def test_lock_upgrade_waits_for_the_ranges_then_what_the_new_lock_names_not_the_floors(tmp_path):
    done = _just(tmp_path, "lock-upgrade")
    assert done.returncode == 0, done.stdout + done.stderr
    argvs = [c["argv"] for c in _calls(tmp_path)]
    waits = [a for a in argvs if a[:1] == ["run"] and "--wait" in a]
    assert [_after(w, "--wait") for w in waits] == ["10", "10"]
    assert not [a for a in argvs if a[:1] == ["run"] and "--floors" in a]
    locked = _locked(tmp_path)
    (tmp_path / "ranges").mkdir()
    ranges = _run(tmp_path / "ranges", "--ranges").stdout.split()
    assert ranges and all(r.startswith("cs-image-system-") and ">=" in r for r in ranges)
    asks = _asks(tmp_path)
    assert len(asks) == 4 and all("--no-deps" in a for a in asks)
    assert all(a[-len(ranges):] == ranges for a in asks[:2])                     # the newest each range allows
    assert all(a[-len(locked):] == locked for a in asks[2:])
    upgrade = argvs.index(["lock", "--upgrade"])
    assert argvs.index(asks[1]) < upgrade < argvs.index(asks[2]) and argvs[-1][:2] == ["pip", "install"]


def test_lock_upgrade_does_not_lock_while_the_newest_in_range_is_not_served(tmp_path):
    done = _just(tmp_path, "lock-upgrade", answers=[LISTED_NOT_FETCHABLE], UV_STUB_WAIT="0")
    assert done.returncode != 0
    assert not [c for c in _calls(tmp_path) if c["argv"][:1] == ["lock"]]


@pytest.mark.parametrize(("recipe", "lock_wait"), [("init", "--no-deps"), ("lock-upgrade", "--wrote")])
def test_a_locked_version_not_yet_installable_fails_the_recipe(tmp_path, recipe, lock_wait):
    done = _just(tmp_path, recipe, answers=[YES], UV_STUB_WAIT="0", UV_STUB_WAIT_IF=lock_wait)
    assert done.returncode != 0
    assert not [c for c in _calls(tmp_path) if c["argv"][:1] == ["sync"]]
    # lock-upgrade has already rewritten the lock when its second wait ends: its last line names it as written
    assert ("uv.lock" in done.stdout.splitlines()[-1]) == (recipe == "lock-upgrade")


@pytest.mark.parametrize("args", [("--wait", "10", "--wrote"), ("--wait", "10", "--wrote", "uv.lock")])
def test_wrote_without_a_name_or_requirements_asks_nothing(tmp_path, args):
    assert _run(tmp_path, *args).returncode == 3
    assert _asks(tmp_path) == []


def test_at_its_bound_a_wait_after_a_change_names_what_was_written(tmp_path):
    done = _run(tmp_path, "--wait", "0", "--wrote", "uv.lock", "--no-deps", "x==1", answers=[no("x==1")])
    assert done.returncode == 1
    [ask] = _asks(tmp_path)
    assert "--no-deps" in ask and ask[-1] == "x==1" and "--wrote" not in ask
    assert "uv.lock" in done.stdout.splitlines()[-1]


# -- the release (T012) -----------------------------------------------------------------------------------------

def _release() -> Any:
    loader = importlib.machinery.SourceFileLoader("family_release_wait", str(REPO / "scripts" / "release"))
    spec = importlib.util.spec_from_loader("family_release_wait", loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def _real_form(monkeypatch, wait_rc: int) -> tuple[Any, list[tuple[str, ...]]]:
    release = _release()
    ran: list[tuple[str, ...]] = []

    def sh(*cmd: str, **kw: Any) -> Any:
        ran.append(cmd)
        out = "0.2.0\n" if "show" in cmd else "cs-image-system-system==0.1.17.dev1\n" if "--floors" in cmd else ""
        return subprocess.CompletedProcess(cmd, wait_rc if "--wait" in cmd else 0, out, "")
    monkeypatch.setattr(release, "sh", sh)
    monkeypatch.setattr(release, "held", lambda version, index, fetch=None: [])
    monkeypatch.setattr(release.shutil, "rmtree", lambda *a, **k: None)
    for name in ("UV_PUBLISH_TOKEN", "PYPI_TOKEN", "TEST_PYPI_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    return release, ran


def _at(ran: list[tuple[str, ...]], *words: str) -> int:
    return next(i for i, cmd in enumerate(ran) if all(w in cmd for w in words))


def test_the_release_waits_for_the_floors_before_it_bumps_or_locks_and_names_published(monkeypatch, capsys):
    release, ran = _real_form(monkeypatch, wait_rc=0)
    assert release.release("0.2.1", "test", dry=False) == 0
    wait = ran[_at(ran, "--wait")]
    assert _after(list(wait), "--wait") == "10" and wait[-1] == "cs-image-system-system==0.1.17.dev1"
    assert _at(ran, "--wait") < _at(ran, "bump") < _at(ran, "lock-upgrade") < _at(ran, "just", "init") \
        < _at(ran, "full-test")
    assert "just published 0.2.1" in capsys.readouterr().out.splitlines()[-1]


def test_the_release_stops_when_the_floors_are_not_installable_nothing_bumped(monkeypatch):
    release, ran = _real_form(monkeypatch, wait_rc=1)
    with pytest.raises(release.Refused):
        release.release("0.2.1", "test", dry=False)
    assert [cmd for cmd in ran if {"bump", "lock-upgrade", "init", "commit"} & set(cmd)
            or cmd[:3] == ("git", "tag", "-a")] == []


def test_published_waits_an_hour_for_the_three_at_the_version(tmp_path):
    done = _just(tmp_path, "published", "0.2.1")
    assert done.returncode == 0, done.stdout + done.stderr
    [wait] = [c["argv"] for c in _calls(tmp_path) if c["argv"][:1] == ["run"]]
    assert _after(wait, "--wait") == "60"
    asks = _asks(tmp_path)
    assert len(asks) == 2 and all(sorted(a[-3:]) == sorted(FAMILY) for a in asks)
    assert all(name in done.stdout.splitlines()[-1] for name in FAMILY)


def test_published_at_its_bound_names_the_package_not_yet_installable(tmp_path):
    done = _just(tmp_path, "published", "0.2.1", answers=[no(FAMILY[1])], UV_STUB_WAIT="0")
    assert done.returncode != 0
    said = done.stdout.splitlines()
    assert any(FAMILY[1] in line for line in said)
    assert "v0.2.1" in said[-1]
