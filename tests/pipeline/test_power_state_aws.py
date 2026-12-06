# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""EC2's power states in the system's words: each raw EC2 state maps onto
the shared vocabulary, and EC2's ``terminated`` is a machine that no
longer exists, never one that is merely stopped.

Carried from cs-image-system-3's ``tests/test_power_state.py``
(specification 007, T040), its two AWS-only cases, every assertion kept.
The vocabulary, the bounded start and "off is not drift" are the core's
and stay there.
"""
from __future__ import annotations

import pytest

from cs_image_system.contract import power_state as ps  # the vocabulary is the contract's; the kit re-exports it


@pytest.mark.parametrize(("raw", "expected"), [
    ("running", ps.RUNNING),
    ("stopped", ps.STOPPED),
    ("pending", ps.STARTING),
    ("stopping", ps.STOPPING),
    ("shutting-down", ps.STOPPING),
    ("terminated", ps.ABSENT),
])
def test_ec2_states_map_onto_our_words(raw, expected):
    from cs_image_system.aws_runtime.aws_runtime_builders import AwsCloudBuilder
    assert AwsCloudBuilder._EC2_POWER[raw] == expected


def test_ec2_terminated_means_gone():
    """The trap the shared vocabulary exists to defuse: on EC2 TERMINATED is
    a machine that no longer exists, where another provider's same word can
    be a machine that can be started again. A caller reading raw provider
    spellings would get one of them backwards."""
    from cs_image_system.aws_runtime.aws_runtime_builders import AwsCloudBuilder
    assert AwsCloudBuilder._EC2_POWER["terminated"] == ps.ABSENT
    assert not ps.exists(AwsCloudBuilder._EC2_POWER["terminated"])
