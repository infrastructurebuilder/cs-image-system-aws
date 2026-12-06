# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""What the AWS plugin puts in a session's ``renew`` reaches its preflight
line: with no profile at all the session is absent, and its line names the
login that renews it.

Carried from cs-image-system-3's ``tests/test_preflight_renew_line.py``
(specification 007, T040), its AWS-only case, every assertion kept. The
line's rules (expired, absent, shorter than the run, self-renewing,
named once) are the core's and stay there.
"""
from __future__ import annotations

from datetime import datetime, timezone

from cs_image_system.engine.commands import preflight

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)


def test_the_aws_plugins_absent_session_carries_its_login_through_the_line(tmp_path):
    """What the AWS plugin puts in ``renew`` reaches the line (no profile at all: absent)."""
    from cs_image_system.aws_runtime import session as aws_session
    status = aws_session.session_status({}, environ={}, aws_dir_=tmp_path)
    info = preflight._from_status("aws-main", "aws", status)
    assert not info.present and status.renew and status.renew in info.line(NOW, expected=30)
