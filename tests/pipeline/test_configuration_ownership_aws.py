# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS family's lookups count this configuration's things alone: an
EBS volume, an S3 bucket or an EC2 machine of our name that carries
another configuration's ``csis_config`` is absent (and noted), an
unlabelled one is still taken for ours, and ``lineage relabel`` gives the
id to one that stands without it.

Carried from cs-image-system-3's ``tests/test_configuration_ownership.py``
(specification 007, T040), its three AWS-only cases, every assertion kept.
The core rule (every module call carries the id; a lookup by name takes
ours or an unlabelled one and never another configuration's) stays there,
on the docker family and the test kit's cloud double.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from family import FixtureRun, copy_config

OURS = "cs-image-action-test"          # the fixture's top-level id
THEIRS = "cs-image-system-walk"
AWS = "aws-east2-runtime"


@pytest.fixture
def run(tmp_path: Path, monkeypatch):
    r = FixtureRun(tmp_path, monkeypatch, config_root=copy_config(tmp_path), dry_run=False)
    try:
        yield r
    finally:
        r.restore_cwd()


def _aws_tags(d: dict[str, str]) -> list[dict[str, str]]:
    return [{"Key": k, "Value": v} for k, v in d.items()]


def _rec(found: dict[str, Any] | None) -> dict[str, Any]:
    assert found is not None
    return found


def test_an_ebs_volume_of_our_name_that_is_theirs_is_absent_and_noted(run, monkeypatch):
    from cs_image_system.aws_tofu_ebs_instance_plugin.tf_storage_builder import TofuEbsStorageBuilder
    from cs_image_system.engine import state_query as sq

    class FakeEC2:
        volumes: list[dict[str, Any]] = []

        def describe_volumes(self, Filters):
            name = next(f["Values"][0] for f in Filters if f["Name"] == "tag:Name")
            return {"Volumes": [v for v in self.volumes if dict((t["Key"], t["Value"]) for t in v["Tags"]).get("Name") == name]}

        def describe_snapshots(self, **kw):
            return {"Snapshots": []}

        def create_tags(self, Resources, Tags):
            self.tagged = (Resources, Tags)
    ec2 = FakeEC2()
    monkeypatch.setattr(TofuEbsStorageBuilder, "_aws_client", lambda self, service: ec2)
    sb = next(b for b in run.ctx.storage_builders.values() if isinstance(b, TofuEbsStorageBuilder))
    storage = next(s for s in sb.model._storages)
    name = storage.get_name()
    theirs = {"VolumeId": "vol-theirs", "State": "in-use", "Size": 100, "Tags": _aws_tags({"Name": name, "csis_config": THEIRS})}
    ours = {"VolumeId": "vol-ours", "State": "available", "Size": 100, "Tags": _aws_tags({"Name": name, "csis_config": OURS})}
    legacy = {"VolumeId": "vol-legacy", "State": "available", "Size": 100, "Tags": _aws_tags({"Name": name})}
    FakeEC2.volumes = [theirs, ours]
    assert _rec(sb._lookup(storage))["id"] == "vol-ours"                       # ours wins over theirs
    FakeEC2.volumes = [theirs, legacy]
    assert _rec(sb._lookup(storage))["id"] == "vol-legacy"                     # unlabelled is still taken for ours
    FakeEC2.volumes = [theirs]
    rec = sb._lookup(storage)
    assert rec == {"present": False, "elsewhere": THEIRS, "what": "an EBS volume"}
    # the harness stubs every storage builder's query_state; this one asks its lookups for real
    def real_query_state(self):
        return {s.get_name(): {"present": (r := self._lookup(s)) is not None, "type": self.capability_type(), **(r or {})}
                for s in self.model._storages}
    monkeypatch.setattr(TofuEbsStorageBuilder, "query_state", real_query_state)
    report = sq.StateReport(run="r")
    found = sq.query_storages(run.ctx, report)
    assert found[name]["present"] is False
    assert any(n.startswith(f"storages/{name}") and THEIRS in n
               for n in report.notes), (report.notes, report.unavailable, found[name])
    # relabel adds the id to a standing volume that lacks it
    FakeEC2.volumes = [legacy]
    assert sb.retag_storage(storage, {"csis_config": OURS}) is True
    assert ec2.tagged == (["vol-legacy"], [{"Key": "csis_config", "Value": OURS}])


def test_an_s3_bucket_of_our_name_that_is_theirs_is_absent(run, monkeypatch):
    from cs_image_system.aws_tofu_ebs_instance_plugin.tf_storage_builder import TofuS3StorageBuilder

    class FakeS3:
        tags: dict[str, str] = {}
        put: dict[str, Any] = {}

        def get_bucket_tagging(self, Bucket):
            return {"TagSet": _aws_tags(self.tags)}

        def get_bucket_lifecycle_configuration(self, Bucket):
            return {"Rules": []}

        def put_bucket_tagging(self, Bucket, Tagging):
            self.put = {Bucket: {t["Key"]: t["Value"] for t in Tagging["TagSet"]}}
    s3 = FakeS3()
    monkeypatch.setattr(TofuS3StorageBuilder, "_aws_client", lambda self, service: s3)
    sb = next(b for b in run.ctx.storage_builders.values() if isinstance(b, TofuS3StorageBuilder))
    storage = next(s for s in sb.model._storages)
    FakeS3.tags = {"csis_config": THEIRS}
    assert sb._lookup(storage) == {"present": False, "elsewhere": THEIRS, "what": "an S3 bucket"}
    FakeS3.tags = {"team": "x"}
    assert _rec(sb._lookup(storage))["state"] == "active"
    assert sb.retag_storage(storage, {"csis_config": OURS}) is True
    assert list(s3.put.values())[0] == {"team": "x", "csis_config": OURS}      # merged, never replaced


def test_aws_machine_lookups_skip_another_configurations_machine(run, monkeypatch):
    from cs_image_system.aws_runtime import aws_utils
    from cs_image_system.aws_runtime.aws_runtime_builders import AwsCloudBuilder

    class FakeEC2:
        instances: list[dict[str, Any]] = []

        def describe_instances(self, Filters):
            name = next(f["Values"][0] for f in Filters if f["Name"] == "tag:Name")
            found = [i for i in self.instances if dict((t["Key"], t["Value"]) for t in i["Tags"]).get("Name") == name]
            return {"Reservations": [{"Instances": found}] if found else []}

        def create_tags(self, Resources, Tags):
            self.tagged = (Resources, Tags)
    ec2 = FakeEC2()
    monkeypatch.setattr(aws_utils, "ec2_client", lambda cfg: ec2)
    rtb = run.ctx.runtime_builders[AWS]
    assert isinstance(rtb, AwsCloudBuilder)
    theirs = {"InstanceId": "i-theirs", "ImageId": "ami-theirs", "State": {"Name": "running"},
              "Tags": _aws_tags({"Name": "test2", "csis_config": THEIRS})}
    FakeEC2.instances = [theirs]
    assert rtb.query_instance_boot_image("test2") is None                 # theirs is not ours to read
    assert rtb.query_instance_power_state("test2") == "absent"
    assert rtb.running_instance_id("test2") is None
    legacy = {"InstanceId": "i-legacy", "ImageId": "ami-legacy", "State": {"Name": "running"}, "Tags": _aws_tags({"Name": "test2"})}
    FakeEC2.instances = [theirs, legacy]
    assert rtb.query_instance_boot_image("test2") == "ami-legacy"         # unlabelled: still ours
    assert rtb.instance_tags("test2") == {"Name": "test2"}
    assert rtb.retag_instance("test2", {"csis_config": OURS}) is True
    assert ec2.tagged == (["i-legacy"], [{"Key": "csis_config", "Value": OURS}])
