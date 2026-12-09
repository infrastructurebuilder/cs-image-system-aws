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
classifier's walk over docker's failures) are the core's and stay there,
proven on docker.

The classifier's walk over AWS's own codes (``ExpiredToken`` in a cause
chain is the environment's failure; ``AccessDenied`` is not a lapse) was
marked aws-only there too, but was not among the cases T040 carried: it
was carried on 2026-12-06, when the review of that specification's T053
found it removed there and proven nowhere. Every assertion as it was.

That walk clears ``CSIS_CONFIG_IDENTITY`` before it asks for the remedy
of a missing identity, as the core's own walk has since its
specification 020 (released in 0.1.21.dev1): from that release the
remedy depends on whether the variable is set, and the case is the
not-set one. Without the clearing, a shell that exports the variable
gets the other remedy and the walk fails.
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


# aws-only (carried after T040, see the docstring): AWS's lapsed-token and refusal codes.
# The core's walk is proven on docker in cs-image-system-3.
def test_the_classifier_walks_the_cause_chain_and_names_nothing_it_does_not_know(monkeypatch):
    monkeypatch.delenv("CSIS_CONFIG_IDENTITY", raising=False)          # the not-set refusal's remedy, below
    from botocore.exceptions import ClientError

    from cs_image_system.base.encryption import MissingIdentityError
    from cs_image_system.engine.commands.load_failures import classify_load_failure
    inner = ClientError({"Error": {"Code": "ExpiredToken", "Message": "The security token included in the request is expired"}}, "ListBuckets")
    outer = RuntimeError("wrapped")
    outer.__cause__ = inner
    f = classify_load_failure(outer)
    assert f is not None and f.kind == "environment" and f.code == 2 and "ExpiredToken" in f.lines[0]
    other = ClientError({"Error": {"Code": "AccessDenied", "Message": "no"}}, "ListBuckets")
    assert classify_load_failure(other) is None                       # a refusal is not a lapse
    assert classify_load_failure(ValueError("TF_VAR_x is odd")) is None   # not the credential message
    f = classify_load_failure(MissingIdentityError("cfg: x: an encrypted value is present but CSIS_CONFIG_IDENTITY is not set"))
    assert f is not None and f.kind == "environment" and "direnv" in f.lines[1]
