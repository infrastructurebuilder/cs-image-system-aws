# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The installed AWS bootstrap section beside the core's: its own secrets
(the two role ARNs) take their places ahead of the core's; it declares the
Actions variable its workflows read (``AWS_REGION``) from its own region
answer; and on a tree that names the AWS family, a run asked for the GitHub
section alone says nothing of the AWS section's identity (its apply_env,
``AWS_PROFILE``).

Carried from cs-image-system-3's ``tests/test_bootstrap.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there.
This file is not ``test_bootstrap_aws.py``, the name the naming rule gives
it, because that name is already the whole of cs-image-system-3's own
``tests/test_bootstrap_aws.py``, carried by T029. The secrets case there
listed the docker section's two secrets (``DOCKER_HOST_SSH_KEY``,
``DOCKER_HOST_KNOWN_HOSTS``) between the core's, as the docker family was
installed beside AWS; no docker section is installed here, so the list is
the AWS section's and the core's alone, in the same order. The file's other
cases (the interview, the rendering, the secrets script, the GitHub
module) are the core's and stay there.
"""
from __future__ import annotations

from pathlib import Path

from starter_support import _starter_copy

from cs_image_system.engine import bootstrap as bs


# AWS-only (specification 007): the installed AWS section's own secrets take their places ahead of the
# core's; T040 carries it. The core order rule is proven in cs-image-system-3 on the core's and the docker
# section's.
def test_the_aws_sections_secrets_keep_their_places_ahead_of_the_cores():
    from cs_image_system.engine.bootstrap.github import secrets_union
    assert [s.name for s in secrets_union(bs.discover())] == [
        "AWS_ROLE_ARN", "AWS_APPLY_ROLE_ARN",
        "CSIS_CONFIG_IDENTITY", "CSIS_PROOF_SSH_KEY"]


# AWS-only (specification 007): the AWS section's own Actions variable; T040 carries it. The core rule (a
# section's variables valued by its own answers) is proven in cs-image-system-3 on a stand-in section.
def test_the_aws_section_declares_the_region_variable_from_its_own_answer():
    # the installed AWS section declares the region variable the AWS workflows read, from its own region answer
    installed = {s.name: s for s in bs.discover()}
    assert [(v.name, v.answer) for v in installed["aws"].variables] == [("AWS_REGION", "region")]


# AWS-only (specification 007): on a tree that names the AWS family, a run asked for the GitHub
# section alone says nothing of the AWS section's identity (its apply_env); T040 carries it. The
# docker starter has no section with an apply_env beside GitHub's, so it cannot show this.
def test_a_github_alone_run_says_nothing_of_the_aws_sections_identity(tmp_path: Path):
    from typer.testing import CliRunner

    from cs_image_system.system.cli import app
    root = _starter_copy(tmp_path, "standard-aws-posix")
    res = CliRunner().invoke(app, ["--root-dir", str(root), "bootstrap", "--quiet", "--section", "github"])
    assert res.exit_code == 0, res.output
    assert "sections wanted: github" in res.output and "export GITHUB_TOKEN" in res.output
    assert "AWS_PROFILE" not in res.output     # GitHub alone

