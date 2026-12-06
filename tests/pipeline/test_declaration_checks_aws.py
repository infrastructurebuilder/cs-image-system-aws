# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The S3 storage builder's own default: a storage naming its own bucket
keeps it, one naming none takes the builder's bucket, and with no builder
bucket either it takes its own name.

Carried from cs-image-system-3's ``tests/test_declaration_checks.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (modifications with nothing to run, the foreign keys, the other
defaults) are the core's and stay there, proven on docker.
"""
from __future__ import annotations

from family import copy_config


# ------------------------------------------------------------ defaults

# AWS-only (specification 007): the S3 storage builder's own default bucket; T040 carries it.
def test_the_builders_bucket_is_the_default_for_storages_naming_none(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from typing import Any, cast

    from family import load_context, stub_environment

    from cs_image_system.aws_tofu_ebs_instance_plugin.tf_storage_builder import TofuS3StorageBuilder
    stub_environment(monkeypatch)
    ctx = load_context(copy_config(tmp_path))
    s3b = cast(Any, ctx.storage_builders["aws-s3"])
    bucket = TofuS3StorageBuilder._bucket_for
    named = cast(Any, SimpleNamespace(bucket_name="its-own", get_name=lambda: "s"))
    unnamed = cast(Any, SimpleNamespace(bucket_name=None, get_name=lambda: "s"))
    assert bucket(s3b, named) == "its-own"
    assert bucket(s3b, unnamed) == s3b.model.bucket_name, "the builder's bucket is the default"
    s3b.model.bucket_name = ""
    assert bucket(s3b, unnamed) == "s"
