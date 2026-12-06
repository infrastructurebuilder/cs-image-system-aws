# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS runtime's tunnel for a POSIX login: ``aws ssm start-session``
with the ``AWS-StartSSHSession`` document, the runtime's region and its
profile, to the running machine's instance id; none for a machine that is
not running.

Carried from cs-image-system-3's ``tests/test_posix_identity.py``
(specification 007, T040), its AWS-only case, every assertion kept. The
POSIX plugin, the accounts sent to a launched machine and a login through
a runtime's tunnel are the core's and stay there, on the docker container
and the test kit's cloud double.
"""
from __future__ import annotations

from typing import Any

from family import copy_config, load_context, stub_environment


def test_the_aws_tunnel_is_ssm_start_ssh_session_with_the_runtimes_region_and_profile(tmp_path, monkeypatch):
    """Loaded from a private copy of the fixture (cs-image-system-3 loaded
    its committed fixture in place), so no load writes into the repository."""
    from cs_image_system.aws_runtime.aws_runtime_builders import AwsCloudBuilder
    stub_environment(monkeypatch)
    ctx = load_context(copy_config(tmp_path))
    rtb: Any = ctx.runtime_builders["aws-east2-runtime"]       # the AWS builder: its model has get_region
    monkeypatch.setattr(AwsCloudBuilder, "running_instance_id", lambda s, n: "i-0abc" if n == "test" else None)
    cmd = rtb.ssh_proxy_command("test") or []
    assert cmd[:8] == ["aws", "ssm", "start-session", "--target", "i-0abc", "--document-name",
                       "AWS-StartSSHSession", "--parameters"]
    assert "portNumber=%p" in cmd and cmd[cmd.index("--region") + 1] == str(rtb.model.get_region())
    profile = rtb.model.get_credentials().get("profile_name")
    assert (cmd[cmd.index("--profile") + 1] == profile) if profile else "--profile" not in cmd
    assert rtb.ssh_proxy_command("not-running") is None
