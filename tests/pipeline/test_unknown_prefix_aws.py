# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS family's own ``type:`` words under a prefix no installed plugin
has: the old prefixes specification 016 renamed (``tf-ebs-instance/tofu``,
``tf-s3-state/s3``) and a mistyped one (``aws-stat/s3``) are refused as one
configuration error naming the installed qualified form
(``aws-tofu-ebs-instance/tofu``, ``aws-state/s3``) and the bare word, and
``validate`` says it in one line and exits 1; the installed forms resolve.

Carried from cs-image-system-3's ``tests/test_unknown_prefix.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was, over this family's fixture. The rule's other
cases (the docker instance root, the core's ``local`` backend, the
unusable plugin, the bare word one class answers to) are the core's and
stay there.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from family import copy_config, load_context, stub_environment
from typer.testing import CliRunner

from cs_image_system.base.registry import UnknownTypeError
from cs_image_system.engine.commands.load_failures import classify_load_failure

runner = CliRunner()

#: the AWS family's instance root and backend
AWS_INSTANCE = ("instance-builders.yml", "    type: tofu\n", "tofu")
AWS_STATE = ("state-backends.yml", "    type: s3\n", "s3")

#: the AWS family's renamed prefixes (spec 016) and a mistyped one (AWS-only, T040)
REFUSED_AWS = [
    pytest.param(AWS_INSTANCE, "tf-ebs-instance/tofu", "aws-tofu-ebs-instance/tofu", id="old-instance-prefix"),
    pytest.param(AWS_STATE, "tf-s3-state/s3", "aws-state/s3", id="old-state-prefix"),
    pytest.param(AWS_STATE, "aws-stat/s3", "aws-state/s3", id="mistyped-prefix"),
]



def _write(root: Path, where: tuple[str, str, str], word: str) -> None:
    path = root / "cfg" / where[0]
    text = path.read_text()
    assert where[1] in text, f"the fixture no longer declares {where[1].strip()!r} in {where[0]}"
    path.write_text(text.replace(where[1], f"    type: {word}\n", 1))


def _refusal(root: Path) -> UnknownTypeError:
    """The unknown-type refusal the load of ``root`` raises, wherever in
    its cause chain."""
    try:
        load_context(root)
    except Exception as e:  # noqa: BLE001 - the chain is read below
        seen: BaseException | None = e
        while seen is not None:
            if isinstance(seen, UnknownTypeError):
                return seen
            seen = seen.__cause__ or seen.__context__
        raise
    pytest.fail("the load was not refused")


def _assert_refused_naming_the_installed_form(where: tuple[str, str, str], written: str, qualified: str,
                                              tmp_path: Path, monkeypatch) -> None:
    stub_environment(monkeypatch)
    root = copy_config(tmp_path)
    _write(root, where, written)
    refused = _refusal(root)
    bare = where[2]
    assert refused.word == written
    assert getattr(refused, "namespace", None) == written.split("/")[0]
    forms = list(getattr(refused, "forms", ()))
    assert qualified in forms and bare in forms, forms
    line = str(refused)
    assert written in line and qualified in line
    # validate reports it as ONE configuration error
    failure = classify_load_failure(refused)
    assert failure is not None and failure.kind == "configuration" and failure.code == 1
    assert len(failure.lines) == 2 and written in failure.lines[0] and qualified in failure.lines[0]


def _assert_validate_refuses_in_one_line(where: tuple[str, str, str], written: str, qualified: str,
                                         tmp_path: Path, monkeypatch) -> None:
    stub_environment(monkeypatch)
    root = copy_config(tmp_path)
    _write(root, where, written)
    from cs_image_system.system.cli import app
    result = runner.invoke(app, ["--root-dir", str(root), "validate"], catch_exceptions=False, input="")
    assert result.exit_code == 1, result.output
    # the configuration errors are the ` - ` entries (the loader's own log of the failure is above them)
    [line] = [ln for ln in result.output.splitlines() if ln.startswith(" - ")]
    assert written in line and qualified in line
    assert "Traceback" not in result.output



@pytest.mark.parametrize("where, written, qualified", REFUSED_AWS)
def test_the_aws_familys_old_prefixes_are_refused_naming_its_installed_form(
        where: tuple[str, str, str], written: str, qualified: str, tmp_path, monkeypatch):
    """AWS-only (T040)."""
    _assert_refused_naming_the_installed_form(where, written, qualified, tmp_path, monkeypatch)


@pytest.mark.parametrize("where, written, qualified", REFUSED_AWS)
def test_validate_refuses_the_aws_familys_old_prefixes_in_one_line_and_exits_1(
        where: tuple[str, str, str], written: str, qualified: str, tmp_path, monkeypatch):
    """AWS-only (T040)."""
    _assert_validate_refuses_in_one_line(where, written, qualified, tmp_path, monkeypatch)


@pytest.mark.parametrize("where, written", [(AWS_INSTANCE, "aws-tofu-ebs-instance/tofu"),
                                            (AWS_STATE, "aws-state/s3")])
def test_the_new_prefixes_resolve(where: tuple[str, str, str], written: str, tmp_path, monkeypatch):
    """AWS-only (T040): spec 016's renamed AWS prefixes resolve."""
    stub_environment(monkeypatch)
    root = copy_config(tmp_path)
    _write(root, where, written)
    assert load_context(root) is not None
