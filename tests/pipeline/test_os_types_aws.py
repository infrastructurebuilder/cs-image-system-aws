# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS storages and the AWS runtime's session agent bake through the OS
type's hooks: for an alpine image the EBS storage and the POSIX group say no
package line at all, EFS installs ``nfs-utils`` and S3 ``curl unzip`` with
``apk``, none says another family's manager, and the AWS runtime refuses the
SSM agent, which Amazon ships no apk of, rather than guess a line.

Carried from cs-image-system-3's ``tests/test_os_types.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the resolver, each type's manager, the docker storage's alpine
lines) are the core's and stay there.
"""
from __future__ import annotations

import re

import pytest
from family import FixtureRun, os_type_for_family

OTHER_MANAGERS = re.compile(r"(?<![a-z0-9])(yum|dnf|apt-get|apt|dpkg|rpm)(?![a-z0-9])")


@pytest.fixture
def fixture_run(tmp_path, monkeypatch):
    run = FixtureRun(tmp_path, monkeypatch)
    yield run
    run.restore_cwd()


def _says_only_apk(lines: list[str]) -> None:
    commands = [l for l in lines if not l.startswith("#")]
    wrong = [l for l in commands if OTHER_MANAGERS.search(l)]
    assert wrong == [], f"an alpine bake would run another family's package manager: {wrong}"



# AWS-only (specification 007): the AWS storages' own alpine lines (ebs: nothing; efs: nfs-utils; s3: curl and
# unzip) and the AWS runtime's refusal of an agent Amazon ships no apk of; T040 carries it.
def test_the_aws_storages_and_agent_bake_through_the_alpine_hooks(fixture_run):
    from cs_image_system.base.image_tests import declared_test_commands
    ctx = fixture_run.ctx
    alpine = os_type_for_family("alpine")
    posix = ctx.group_builders["posix-local"]
    ebs, efs, s3 = (ctx.storage_builders[n] for n in ("aws-ebs", "aws-efs", "aws-s3"))
    for b in (posix, ebs):
        lines = b.base_image_prerequisites("alpine") + b.verify_commands("alpine")
        _says_only_apk(lines)
        assert not any("apk" in l for l in lines), "nothing to install: no package line at all"
    efs_lines = efs.base_image_prerequisites("alpine")
    s3_lines = s3.base_image_prerequisites("alpine")
    assert "sudo apk add --no-cache nfs-utils" in efs_lines
    assert any("sudo apk add --no-cache curl unzip" in l for l in s3_lines)
    _says_only_apk(efs_lines + s3_lines + efs.verify_commands("alpine") + s3.verify_commands("alpine"))
    # the runtimes' session agents
    aws = next(r for r in ctx.runtime_builders.values() if r.session_mechanism() == "ssm")
    with pytest.raises(ValueError, match="no agent package in the apk format"):
        aws.session_agent_commands("alpine")      # Amazon ships no apk of its agent: refused, not guessed
    # the declared package tests
    checks = declared_test_commands({"packages": ["nfs-utils"]}, os_type=alpine)
    assert checks == [alpine.package_present_check("nfs-utils")]
    assert "apk info -e nfs-utils" in checks[0]
    _says_only_apk(checks)
    # the local modification tests' ansible preparation
    assert alpine.ansible_python_install_command() == "command -v python3 >/dev/null 2>&1 || apk add --no-cache python3"
