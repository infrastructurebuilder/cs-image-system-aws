# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The in-bake verification of an AWS base image: the AWS bake ends with a
verification provisioner that checks the admin user and its key, the
declared POSIX type's tools, AWS's storage types' prerequisites (the EFS
mount helper, the AWS command line) and the image's declared tests, and it
is the last provisioner of its source.

Carried from cs-image-system-3's ``tests/test_image_tests.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the verification's shape, activation, the ``tests:`` spec, lineage's
assertion counts) are the core's and stay there, proven on docker.
"""
from __future__ import annotations

from pathlib import Path

from family import FixtureRun

#: the AWS family's bake
AWS_BASE_BUILD = Path("base-image/pckr-ebs-ans/image-generation/block-000/pckr-ebs-ans-image-generation-block-000-build.pkr.hcl")


def _section(build: str, label: str) -> str:
    """The verify provisioner block for one source."""
    key = f"in-bake verification for {label}"
    start = build.index(key)
    end = build.find("  # ", start + len(key))
    return build[start:end if end > 0 else None]



def test_base_image_bake_ends_with_capability_verification(tmp_path, monkeypatch):
    """AWS-only (specification 007, for T040): the prerequisite checks of
    AWS's storage types (the EFS mount helper, the AWS command line) in the
    AWS base image's verification. The core's shape is shown on docker in
    cs-image-system-3; a storage type's prerequisites in the verification, on the cloud
    double (``packages/system/tests/test_cloud_double_in_bake_prerequisites.py``)."""
    fixture_run = FixtureRun(tmp_path, monkeypatch)
    try:
        assert fixture_run.run(["base-image"], apply=False).ok
        build = (fixture_run.generated / AWS_BASE_BUILD).read_text()
    finally:
        fixture_run.restore_cwd()
    sect = _section(build, "base image basic-rh-10")
    assert '"set -e",' in sect
    assert "id -u csisadmin" in sect and "authorized_keys" in sect
    # the fixture's admin key is encrypted, so the emission carries
    # the ciphertext and the key body is taken in the shell, after materialize
    assert "ENC[age:" in sect and "awk '{print $2}'" in sect          # key body verified
    assert "AAAAC3NzaC1lZDI1NTE5AAAAIPlaceholderKey" not in sect
    assert "command -v groupadd >/dev/null" in sect                  # the declared posix type's tools
    assert "mount.efs" in sect and "command -v aws" in sect
    assert "rpm -q nfs-utils" in sect                                 # the fixture's declared tests
    # verification is the LAST provisioner for that source
    assert build.rindex('only   = ["amazon-ebs.basic-rh-10"]') == sect.index('only   = ["amazon-ebs.basic-rh-10"]') + build.index("in-bake verification for base image basic-rh-10")

