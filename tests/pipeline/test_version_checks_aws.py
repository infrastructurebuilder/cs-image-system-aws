# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS family's own version checker: ``aws-cli`` is found by the tool's
name before the generic default, and the checker reads the AWS command
line's version and judges the requirement (a satisfied one passes and is
said; an unsatisfied one is refused naming the version and the
requirement).

Carried from cs-image-system-3's ``tests/test_version_checks.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was. The file's other cases (the lookup order and the
other tools' checkers, the refusals, the fixture's requirements) are the
core's and stay there.
"""
from __future__ import annotations

from pathlib import Path

import pytest

#: the AWS family's own tool, read by its own checker
AWS_CANNED = {
    "aws-cli": ("executable", "aws-cli/2.36.33 Python/3.14.7 Darwin/24.6.0 source/x86_64", ">=2.32", "2.36.33"),
}



@pytest.fixture
def plugins():
    """The installed plugins in a registry of the test's own: where a
    checker is looked up, as a run looks it up in ``ctx.reg``."""
    from cs_image_system.engine.loader import installed_registry
    return installed_registry()


def _fake(tmp_path: Path, name: str, output: str) -> str:
    script = tmp_path / f"fake-{name}"
    body = "\n".join(output.splitlines())
    script.write_text("#!/bin/sh\ncat <<'CSIS_EOF'\n" + body + "\nCSIS_EOF\n")
    script.chmod(0o755)
    return str(script)


def _checker(plugins, name: str, type_: str) -> str:
    from cs_image_system.base.models.executable import ExecutableModel
    from cs_image_system.engine.commands.validate import version_checker_for
    found = version_checker_for(ExecutableModel(name=name, type_=type_), plugins)
    assert found is not None, name
    return found.__name__


# AWS-only (specification 007): the AWS family's own checker of `aws-cli`, found by the tool's name; T040
# carries it. The core rule (a name's own checker before the generic default) is proven on docker's in cs-image-system-3.
def test_the_aws_cli_is_found_by_name_before_the_generic_default(plugins):
    assert _checker(plugins, "aws-cli", "executable") == "AwsCLIVersionChecker"


def _reads_and_judges(plugins, tmp_path: Path, name: str, canned: tuple[str, str, str, str]) -> None:
    from cs_image_system.base.models.executable import ExecutableModel
    from cs_image_system.engine.commands.validate import check_single_version
    type_, output, requirement, version = canned
    binary = _fake(tmp_path, name, output)
    checked: list[str] = []
    assert check_single_version(ExecutableModel(name=name, type_=type_, binary=binary, version=requirement), plugins, checked=checked) == []
    assert checked == [f"{name} {version} ok ({requirement})"]
    (error,) = check_single_version(ExecutableModel(name=name, type_=type_, binary=binary, version=f">{version}"), plugins)
    assert f"{name} {version}" in str(error) and f">{version}" in str(error)


# AWS-only (specification 007): the AWS family's own checker reads `aws-cli`'s version; T040 carries it.
@pytest.mark.parametrize("name", sorted(AWS_CANNED))
def test_the_aws_checker_reads_its_tools_version_and_judges_the_requirement(plugins, tmp_path, name):
    _reads_and_judges(plugins, tmp_path, name, AWS_CANNED[name])
