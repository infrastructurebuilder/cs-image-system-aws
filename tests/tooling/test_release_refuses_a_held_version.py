# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""A release of the family never reuses a version an index has listed for
any of its three names, and never guesses when the index cannot be asked.
The index is answered by a stand-in; nothing reaches the network."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "release"


def _release():
    loader = importlib.machinery.SourceFileLoader("family_release", str(SCRIPT))
    spec = importlib.util.spec_from_loader("family_release", loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def _index(listed: dict[str, list[str]]):
    def fetch(url: str) -> bytes | None:
        name = url.split("/pypi/")[1].split("/")[0]
        if name not in listed:
            return None                                   # a name the index does not know
        return json.dumps({"releases": {v: [] for v in listed[name]}}).encode()
    return fetch


def test_a_version_any_of_the_three_names_holds_is_named():
    release = _release()
    fetch = _index({"cs-image-system-aws-runtime-plugin": ["0.1.10", "0.2.0"],
                    "cs-image-system-aws-tofu-ebs-instance-plugin": ["0.1.10"]})
    assert release.held("0.2.0", "pypi", fetch) == ["cs-image-system-aws-runtime-plugin"]
    assert release.held("0.1.10", "pypi", fetch) == ["cs-image-system-aws-runtime-plugin",
                                                     "cs-image-system-aws-tofu-ebs-instance-plugin"]


def test_a_version_none_holds_is_free():
    release = _release()
    assert release.held("0.2.1", "test", _index({"cs-image-system-aws-state-plugin": ["0.2.0"]})) == []
    assert release.held("0.2.1", "pypi", _index({})) == []          # a name the index does not know


def test_an_index_that_cannot_be_asked_refuses_rather_than_guess():
    release = _release()

    def down(url: str) -> bytes | None:
        raise release.Refused("the index could not be asked")
    with pytest.raises(release.Refused):
        release.held("0.2.1", "pypi", down)


#: the commands a release may run before it changes anything: it reads the
#: version and the tags, and nothing else
_READS = (("bump-my-version", "show"), ("git", "tag", "--list"), ("git", "status", "--porcelain"))


def _reads_only(ran: list[tuple[str, ...]]) -> bool:
    return all(any(all(w in cmd for w in read) for read in _READS) for cmd in ran)


def _recorded(monkeypatch, release, current: str) -> list[tuple[str, ...]]:
    """Every command the release runs, answered as a quiet checkout at
    ``current`` would answer it; no upload may run."""
    ran: list[tuple[str, ...]] = []

    def sh(*cmd: str, **kw):
        ran.append(cmd)
        return type("Done", (), {"stdout": f"{current}\n" if "show" in cmd else "", "returncode": 0})()

    def no_upload(*a, **kw):
        raise AssertionError(f"an upload ran: {a}")
    monkeypatch.setattr(release, "sh", sh)
    monkeypatch.setattr(release.subprocess, "run", no_upload)
    monkeypatch.setattr(release.shutil, "rmtree", lambda *a, **k: None)
    for name in ("UV_PUBLISH_TOKEN", "PYPI_TOKEN", "TEST_PYPI_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    return ran


@pytest.mark.parametrize("dry", [True, False])
def test_a_version_either_index_ever_held_refuses_the_release(monkeypatch, dry):
    """A version either index ever listed is refused before anything changes
    (PyPI's from before 1.0's decision among them)."""
    release = _release()
    listed = {"pypi": {"cs-image-system-aws-state-plugin": ["0.2.0"]},
              "test": {"cs-image-system-aws-state-plugin": ["0.2.1"]}}
    answered: list[tuple[str, str]] = []

    def held(version, index, fetch=None):
        names = [n for n, vs in listed[index].items() if version in vs]
        if names:
            answered.append((version, index))
        return names
    monkeypatch.setattr(release, "held", held)
    for version, holder in (("0.2.1", "test"), ("0.2.0", "pypi")):
        ran = _recorded(monkeypatch, release, version)
        with pytest.raises(release.Refused) as refused:
            release.release(version, "test", dry=dry)
        assert not isinstance(refused.value, release.Declined)
        assert answered[-1] == (version, holder) and _reads_only(ran), ran


def test_without_a_token_the_dry_form_changes_nothing(monkeypatch):
    release = _release()
    monkeypatch.setattr(release, "held", lambda version, index, fetch=None: [])
    ran = _recorded(monkeypatch, release, "0.2.0")
    assert release.release("0.2.0", "test", dry=True) == 0
    assert _reads_only(ran), ran


def test_without_a_token_the_real_form_tags_and_uploads_nothing(monkeypatch):
    """No token here: the tag is made and its push publishes; no upload
    runs from the checkout (the recorder refuses one)."""
    release = _release()
    monkeypatch.setattr(release, "held", lambda version, index, fetch=None: [])
    ran = _recorded(monkeypatch, release, "0.2.0")
    assert release.release("0.2.0", "test", dry=False) == 0
    assert ran[-1][:4] == ("git", "tag", "-a", "v0.2.0"), ran


def test_pypi_is_refused_by_the_decision_before_anything_is_asked(monkeypatch):
    """Until 1.0 a release goes to TestPyPI alone (cs-image-system-3
    specification 013): the decision's own exit, 2, with nothing asked or
    changed."""
    release = _release()

    def nothing(*a, **kw):
        raise AssertionError("asked or changed something")
    monkeypatch.setattr(release, "held", nothing)
    monkeypatch.setattr(release, "sh", nothing)
    for dry in ("yes", "no"):
        assert release.main(["patch", "pypi", dry]) == 2
    with pytest.raises(release.Declined):
        release.release("patch", "pypi", dry=True)
