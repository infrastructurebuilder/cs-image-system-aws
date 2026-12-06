# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""``runtime describe`` reads the AWS runtime's own facts from the
configuration: its account and region, the images baked there, its
storages by the names the cloud knows them by (a bucket of the S3 root's
making), its instances and whether it is ephemeral.

Carried from cs-image-system-3's ``tests/test_runtime_facts.py``
(specification 007, T040), its AWS-only case, every assertion kept. The
recipes' configuration-driven rules (describe, emptiness, the bake filter,
``--apply-runtime``) are the core's and stay there, on the docker runtime
and the test kit's doubles.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from family import FixtureRun, copy_config

AWS = "aws-east2-runtime"
#: the AWS runtime's bucket, by the name the cloud knows it by
BUCKET = "noscsb-csis-test-514190660293-default-bucket"


@pytest.fixture
def run(tmp_path: Path, monkeypatch):
    r = FixtureRun(tmp_path, monkeypatch, config_root=copy_config(tmp_path))
    try:
        yield r
    finally:
        r.restore_cwd()


def test_describe_reads_the_aws_account_region_and_bucket_name(run):
    """The AWS runtime's own facts (its account and region, and a bucket
    known to the cloud by a name of the AWS storage root's making)."""
    from cs_image_system.engine.commands.runtime_facts import describe_runtime
    facts = describe_runtime(run.ctx, AWS)
    assert facts["account_id"] == "514190660293" and facts["region"] == "us-east-2"
    assert facts["images"] == ["my-deb-12", "basic-rhel-9", "basic-rh-10", "imgfile-basic-cloudflow",
                               "imgfile-basic-dask", "imgfile-data-science", "imgfile-basic-cloudflow-two",
                               "imgfile-basic-dask-two", "imgfile-posix", "imgfile-basic-cloudflow-notdocker"]
    assert facts["storages"]["mnt_data"]["cloud_name"] == "mnt_data"
    assert facts["storages"]["default-bucket"]["cloud_name"] == BUCKET
    assert facts["instances"] == ["test", "test2"] and facts["ephemeral"] is False   # the fixture's AWS runtime is not
