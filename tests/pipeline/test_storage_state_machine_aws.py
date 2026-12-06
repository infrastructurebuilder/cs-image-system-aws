# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The storage roots and the storage state machine, in the AWS family's
own words: the EFS access points' gids, path and permissions, the EBS
root's lack of gids and the S3 ``public_read`` emission; the S3 wipe a
bucket's destroy fires, whitelisted in that root's gate alone; and the S3
lookup asking for the storage's own bucket.

Carried from cs-image-system-3's ``tests/test_storage_state_machine.py``
(specification 007, T040), its AWS-only cases, every assertion kept. The
core's state machine (transitions, the attach rule, the gate, archiving's
guard, single-attach cardinality) stays there, on the docker volume and
the test kit's cloud double.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, cast

import pytest
import yaml
from family import FixtureRun, command_lines, copy_config, load_context, stub_environment, tree


@pytest.fixture
def fixture_run(tmp_path, monkeypatch):
    run = FixtureRun(tmp_path, monkeypatch)
    yield run
    run.restore_cwd()


def _write_yaml(path: Path, data) -> None:
    path.write_text(yaml.safe_dump(data, sort_keys=False))


def _prepared(tmp_path, monkeypatch, mutate):
    """A config copy mutated BEFORE the context loads."""
    root = copy_config(tmp_path)
    mutate(root)
    return FixtureRun(tmp_path, monkeypatch, config_root=root)


def _set_storage(root: Path, name: str, **fields) -> None:
    for p in (root / "storages").glob("*.y*ml"):
        data = yaml.safe_load(p.read_text()) or {}
        found = [s for s in data.get("storages") or [] if s["name"] == name]
        for s in found:
            s.update(fields)
        if found:
            _write_yaml(p, data)


def _seed_storage_state(root: Path, states: dict[str, str]) -> None:
    ms = root / "meta-state"
    ms.mkdir(exist_ok=True)
    _write_yaml(ms / "storage-state.yaml",
                {"storages": {n: {"state": s, "history": [{"from": None, "to": s, "run": "seed"}]}
                              for n, s in states.items()}})


def test_storage_root_takes_the_posix_gids_and_keeps_its_own_state(fixture_run):
    """The EFS access points' gids, path and permissions, the EBS root's
    lack of gids and the S3 public_read emission are the AWS family's; the
    core half (a storage root keeps its own state in its declared backend)
    is cs-image-system-3's."""
    assert fixture_run.run(["identity", "storage"], apply=False).ok
    efs = tree(fixture_run.generated / "storage" / "aws-efs" / "storage-generation")
    root = efs["aws-efs-storage-generation.tf"]
    # the POSIX groups' gids are declared, not exported by an identity root: no remote-state read
    assert "terraform_remote_state" not in root
    module = efs["aws-efs-storage-generation-storage-efs_storage.tf"]
    assert re.search(r'"coops" = \{\s*"gid" = 3102\b', module) and re.search(r'"stofs" = \{\s*"gid" = 3103\b', module)
    assert '"path" = "/coops"' in module and '"permissions" = "2775"' in module
    assert 'output "storage_efs_storage"' in module
    # the storage root keeps its own state in the second S3 backend
    backend = efs["aws-efs-storage-generation.tfbackend.hcl"]
    assert 'bucket = "my-east1-tfstate-bucket"' in backend and 'key = "statefiles/csia/aws_efs.tfstate"' in backend
    # ebs carries no gid at the cloud level (ownership is applied at mount time)
    ebs = tree(fixture_run.generated / "storage" / "aws-ebs" / "storage-generation")
    assert "group_gids" not in ebs["aws-ebs-storage-generation-storage-mnt_data.tf"]
    s3 = tree(fixture_run.generated / "storage" / "aws-s3" / "storage-generation")
    assert "public_read = true" in s3["aws-s3-storage-generation-storage-default_bucket.tf"]


def test_destroy_transition_fires_plugin_action_and_whitelists_only_that_destroy(tmp_path, monkeypatch):
    """The AWS family's own wipe command for an S3 bucket before its
    destroy; the core rule (a plugin's transition action fires before a
    destroy, whitelisted in that root's gate alone) is proven on the cloud
    double's bucket in cs-image-system-3."""
    run = _prepared(tmp_path, monkeypatch, lambda root: (
        _seed_storage_state(root, {"default-bucket": "active"}),
        _set_storage(root, "default-bucket", state="destroyed")))
    try:
        summary = run.run(["storage"], apply=False)
        assert summary.ok, summary.validation_errors
        s3 = tree(run.generated / "storage" / "aws-s3" / "storage-generation")
        assert 'module "storage_default_bucket"' not in s3["aws-s3-storage-generation-storage-default_bucket.tf"]
        assert "DESTROYED (tombstone" in s3["aws-s3-storage-generation-storage-default_bucket.tf"]
        cmds = command_lines((run.generated / "storage" / "run-storage.sh").read_text())
        assert any("aws s3 rm s3://noscsb-csis-test-514190660293-default-bucket --recursive --profile noaa" in c for c in cmds)
        gates = [c for c in cmds if "gate-plan" in c]
        s3_gate = next(c for c in gates if 'cd "aws-s3/storage-generation"' in c)
        assert "--allow-destroy module.storage_default_bucket" in s3_gate
        for other in (c for c in gates if c is not s3_gate):
            assert "--allow-destroy" not in other
    finally:
        run.restore_cwd()


def test_the_s3_lookup_asks_for_the_storages_own_bucket(tmp_path: Path, monkeypatch):
    """The core rule of a non-POSIX store's lookup is proven on the cloud
    double's bucket in cs-image-system-3."""
    from types import SimpleNamespace

    from cs_image_system.aws_tofu_ebs_instance_plugin.tf_storage_builder import TofuS3StorageBuilder
    stub_environment(monkeypatch)
    ctx = load_context(copy_config(tmp_path))
    s3b = ctx.storage_builders["aws-s3"]
    asked: list[str] = []
    fake = SimpleNamespace(get_bucket_tagging=lambda Bucket: asked.append(Bucket) or {"TagSet": []})
    monkeypatch.setattr(TofuS3StorageBuilder, "_aws_client", lambda self, service: fake)
    storage = next(s for s in ctx.storages if str(s.get_type()) == "aws-s3")
    TofuS3StorageBuilder._lookup(cast(Any, s3b), storage)
    expected = getattr(storage, "bucket_name", None) or storage.get_name()
    assert asked == [expected], asked
    other = SimpleNamespace(bucket_name="second-bucket", get_name=lambda: "second")
    TofuS3StorageBuilder._lookup(cast(Any, s3b), cast(Any, other))
    assert asked[-1] == "second-bucket", "a second storage on the same builder is its own bucket"
