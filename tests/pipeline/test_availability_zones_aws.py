# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""A declared availability zone reaches the AWS EBS root's module call.

Carried from cs-image-system-3's ``tests/test_availability_zones.py``
(specification 007, T040), its AWS-only case. The core's zone rules (a
zone is declared, never inferred; an unset zone and a regional storage
constrain nothing; an incompatible set is refused at validate) stay
there, on the test kit's cloud double and its zonal disk.
"""
from __future__ import annotations


def test_a_declared_zone_reaches_the_module_call():
    """Declaring a zone must PIN it, or validate would be checking a value the
    emission ignores -- the module derives one from the subnet otherwise."""
    import inspect

    from cs_image_system.aws_tofu_ebs_instance_plugin.tf_storage_builder import TofuEbsStorageBuilder
    src = inspect.getsource(TofuEbsStorageBuilder.module_args)
    assert 'getattr(storage, "availability_zone", None)' in src
    assert src.index('getattr(storage, "availability_zone", None)') < src.index("default_availability_zone")
