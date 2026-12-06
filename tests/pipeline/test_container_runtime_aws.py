# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The S3 state backends' session is the AWS runtime's: the AWS state
plugin's hook reads it through the runtime's, so ``preflight`` puts the
fixture's s3 backends, which share the runtimes' profile, in the one line
per credential source, with their type word.

Carried from cs-image-system-3's ``tests/test_container_runtime.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion as it was. There it read a copy of the shared fixture with
a docker runtime added by overlay, its daemon answered by a stand-in; no
docker runtime is installed here, so ``prepared`` is a plain copy of this
family's fixture under the family's stubs, and nothing stands in for a
daemon. The file's other cases (the container runtime, its daemon, its
emission) are the docker family's and stay there.
"""
from __future__ import annotations

import pytest
from family import copy_config, load_context, stub_environment


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    root = copy_config(tmp_path)
    stub_environment(monkeypatch)
    return root


# AWS-only (specification 007): the s3 backends' session is the AWS runtime's, read by the AWS state
# plugin's hook through the runtime's; T040 carries it. The core rule is proven in cs-image-system-3 on `local`.
def test_the_s3_backends_ride_the_aws_runtimes_session_line(prepared, monkeypatch):
    from cs_image_system.engine.commands import preflight
    infos = preflight.session_infos(load_context(prepared))
    # the fixture's s3 backends share the runtimes' profile, so they ride in the one line per credential
    # SOURCE, with their type word
    assert any("state s3-" in i.runtime and "s3" in i.provider.split(", ") for i in infos), [i.runtime for i in infos]
