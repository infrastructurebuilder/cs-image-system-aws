# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""Lapsed AWS keys are the environment's failure: a load that fails on
EC2's ``RequestExpired``, wrapped as the AWS runtime wraps it, is one line
naming it and exit 2 under ``validate``, with no traceback.

Carried from cs-image-system-3's ``tests/test_load_failures.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked aws-only there,
every assertion as it was, over this family's fixture. The file's other
cases (a reserved name, no age identity, an unknown failure, the
classifier's walk) are the core's and stay there, proven on docker.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from family import copy_config, stub_environment
from typer.testing import CliRunner

runner = CliRunner()


def _invoke(root: Path, *args: str, catch: bool = False):
    from cs_image_system.system.cli import app
    return runner.invoke(app, ["--root-dir", str(root), *args], catch_exceptions=catch, input="")


@pytest.fixture
def cli_root(tmp_path, monkeypatch):
    stub_environment(monkeypatch)
    return copy_config(tmp_path)



# aws-only (T040 carries it): AWS's own classifier and its words. The core's
# "a plugin's known failure is one line, exit 2" is proven on docker in cs-image-system-3.
def test_lapsed_aws_keys_are_the_environments_failure_with_the_remedy_for_keys(cli_root, monkeypatch):
    from botocore.exceptions import ClientError

    from cs_image_system.system import cli as gc  # patched where it is read
    err = ClientError({"Error": {"Code": "RequestExpired", "Message": "Request has expired."}}, "DescribeVpcs")

    def boom(*a, **kw):
        raise RuntimeError("Failed to create EC2 client") from err         # wrapped, as the runtime wraps it
    monkeypatch.setattr(gc, "read_config_and_transform", boom)
    result = _invoke(cli_root, "validate")
    assert result.exit_code == 2, result.output
    assert "RequestExpired" in result.output and "Traceback" not in result.output
