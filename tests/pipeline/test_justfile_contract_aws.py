# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""``preflight`` in the AWS runtime's words, over this family's fixture: an
absent AWS session is reported with its own reason and exits 2; static keys
are present as "env keys" and NOT JUDGED, so the closing line is never
"every session present"; and the AWS runtime declares the ``AWS_`` prefix,
so an empty AWS secret is flagged by name.

Carried from cs-image-system-3's ``tests/test_justfile_contract.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there.
The shared fixture there also declared a docker runtime with a synthetic
daemon, and two of these cases asserted its line too: the absent-session
case that ``docker-fixture`` is named, the static-keys case the daemon's
answer (``engine stub``), with the daemon made to answer. No docker runtime
is installed here, so those two assertions and the daemon's stand-in are
left out, and every assertion about the AWS lines is kept; the
``GOOGLE_APPLICATION_CREDENTIALS`` file the static-keys case sets is kept,
inert here as it said it would be. The file's other cases (the Justfile's
recipes, the docker daemon's line, the core's empty-credential rule) are
the core's and stay there.
"""
from __future__ import annotations

import json

from family import FIXTURE_CONFIG


def _preflight(monkeypatch, **env: str):
    """`preflight` over the fixture: it LOADS the configuration (the load
    reaches no cloud and needs no session -- the harness's identity and
    dummies open the tree) and reads the sessions from it."""
    from family import stub_environment
    from typer.testing import CliRunner

    from cs_image_system.system.cli import app
    stub_environment(monkeypatch)
    for var in ("AWS_PROFILE", "AWS_ACCESS_KEY_ID"):
        monkeypatch.delenv(var, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return CliRunner().invoke(app, ["--root-dir", str(FIXTURE_CONFIG), "preflight"])


# AWS-only (specification 007): the AWS runtime's absent session and its own reason; T040 carries it.
def test_preflight_reports_the_absent_aws_session_with_its_reason(monkeypatch):
    # conftest: an empty AWS dir -- every session absent
    result = _preflight(monkeypatch)
    assert result.exit_code == 2, result.output
    assert "aws-east2-runtime" in result.output
    assert "not in" in result.output or "no SSO token" in result.output      # the aws line's reason
    assert "EXPIRED" in result.output and "renew" in result.output


# AWS-only (specification 007): AWS's static keys, its own words ("env keys"); T040 carries it. The core rule
# (a present session nobody can judge never makes the closing line green) is proven on the cloud double in
# cs-image-system-3's packages/system/tests/test_cloud_double_preflight_and_os_types.py.
def test_preflight_passes_with_static_keys_and_an_adc(monkeypatch, tmp_path):
    adc = tmp_path / "adc.json"                  # present while the fixture declares a Google Cloud session; inert here
    adc.write_text(json.dumps({"type": "authorized_user"}))
    result = _preflight(monkeypatch, AWS_ACCESS_KEY_ID="AKIA-test", GOOGLE_APPLICATION_CREDENTIALS=str(adc))
    assert result.exit_code == 0, result.output
    assert "env keys" in result.output
    # keys are present and NOT JUDGED, never "every session present"
    assert "every session present" not in result.output and "NOT JUDGED" in result.output


# AWS-only (specification 007): the AWS runtime declares the AWS_ prefix, so its empty secret is flagged; T040
# carries it.
def test_preflight_flags_an_empty_aws_secret_by_the_aws_prefix():
    from cs_image_system.engine.commands.preflight import empty_environment_credentials
    from cs_image_system.engine.loader import installed_registry
    assert empty_environment_credentials(installed_registry(),
                                         {"TF_VAR_X": "", "OKTA_API_TOKEN": "", "AWS_PROFILE": "p", "HOME": "",
                                          "AWS_SECRET_ACCESS_KEY": ""}) == \
        ["AWS_SECRET_ACCESS_KEY", "TF_VAR_X"]

