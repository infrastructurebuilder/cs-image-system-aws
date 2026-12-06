# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS plugin's reading of static keys: a profile without SSO, or keys
in the environment, is present and NOT JUDGED, and a value is never
printed; a fixed expiry and a credential that renews itself are judged as
before.

Carried from cs-image-system-3's ``tests/test_preflight_sessions.py``
(specification 007, T040), its AWS-only case, every assertion kept. The
preflight command's refusal to close green over a session it cannot judge
is the core's and stays there, on the test kit's cloud double.
"""
from __future__ import annotations


def test_static_keys_are_present_and_not_judged(tmp_path):
    from datetime import datetime, timezone

    from cs_image_system.aws_runtime import session as aws_session  # the plugin reads; the core judges
    from cs_image_system.engine.commands import preflight
    d = tmp_path / "aws"
    d.mkdir()
    (d / "config").write_text("[profile static]\nregion = us-east-2\n")
    info = preflight._from_status("r", "aws", aws_session.session_status({"profile": "static"}, environ={}, aws_dir_=d))
    assert info.present and not info.judged
    line = info.line(datetime.now(timezone.utc), expected=30)
    assert "NOT JUDGED" in line
    env = preflight._from_status("r", "aws", aws_session.session_status({}, environ={"AWS_ACCESS_KEY_ID": "AKIA-test"}, aws_dir_=d))
    assert env.present and not env.judged and "NOT JUDGED" in env.line(datetime.now(timezone.utc), 30)
    assert "AKIA-test" not in env.line(datetime.now(timezone.utc), 30)          # never a value
    # the judged kinds are unchanged: a fixed expiry, a credential that renews itself (and was checked)
    assert preflight.SessionInfo("r", "aws", "p", datetime.now(timezone.utc)).judged
    assert preflight.SessionInfo("r", "some-cloud", "token", None, "refreshes itself", renews=True).judged
