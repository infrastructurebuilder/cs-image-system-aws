# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""Storage semantics, in the AWS family's own words: archiving an EBS
volume (its snapshot commands, before the plan and after the apply),
destroying an archived one (its snapshot deleted, nothing whitelisted), the
EBS lookup of an archived volume (the snapshot, never the volume), and the
data lifecycles the S3 and EFS roots realize (S3 storage classes, EFS's
transition to IA) and refuse per builder.

Carried from cs-image-system-3's ``tests/test_storage_semantics.py``
(specification 007, T040), its AWS-only cases, every assertion kept. The
core's ordering and refusals (a tombstone is a new generation, an
undeclared storage is a whitelisted destroy, a builder that cannot archive
refuses ``archived``, the read model's lifecycles) stay in
cs-image-system-3, on the docker volume and the test kit's cloud double.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from family import FixtureRun, command_lines, copy_config


def _record(root: Path, name: str, state: str, facts: dict | None = None, generation: int = 1) -> None:
    ms = root / "meta-state"
    ms.mkdir(exist_ok=True)
    p = ms / "storage-state.yaml"
    data = yaml.safe_load(p.read_text()) if p.exists() else {}
    data.setdefault("storages", {})[name] = {
        "state": state, "generation": generation,
        "history": [{"from": None, "to": "active", "run": "r0", "generation": 1}]
        + ([{"from": "active", "to": "destroyed", "run": "r1", "generation": 1}] if state == "destroyed" else []),
        **({"facts": facts} if facts else {}),
    }
    p.write_text(yaml.safe_dump(data, sort_keys=True))


def _undeclare_instance(root: Path, *names: str) -> None:
    p = root / "instances" / "instances.yaml"
    d = yaml.safe_load(p.read_text()) or {}
    d["instances"] = [i for i in (d.get("instances") or []) if i["name"] not in names]
    p.write_text(yaml.safe_dump(d, sort_keys=False))


def _set_storage_state(root: Path, name: str, state: str) -> None:
    for p in (root / "storages").glob("*.y*ml"):
        d = yaml.safe_load(p.read_text()) or {}
        changed = False
        for s in d.get("storages") or []:
            if s.get("name") == name:
                s["state"] = state
                changed = True
        if changed:
            p.write_text(yaml.safe_dump(d, sort_keys=False))


def _set_storage_lifecycle(root: Path, name: str, spec) -> None:
    for p in (root / "storages").glob("*.y*ml"):
        d = yaml.safe_load(p.read_text()) or {}
        changed = False
        for s in d.get("storages") or []:
            if s.get("name") == name:
                if spec is None:
                    s.pop("lifecycle", None)
                else:
                    s["lifecycle"] = spec
                changed = True
        if changed:
            p.write_text(yaml.safe_dump(d, sort_keys=False))


@pytest.fixture
def prepared(tmp_path: Path, monkeypatch):
    """A private copy of the fixture as it is (no instance made ephemeral,
    unlike conftest's ``prepared``), and a factory for stubbed runs over it."""
    root = copy_config(tmp_path)
    runs: list[FixtureRun] = []

    def make(**kw) -> FixtureRun:
        run = FixtureRun(tmp_path, monkeypatch, config_root=root, **kw)
        runs.append(run)
        return run
    try:
        yield root, make
    finally:
        for r in runs:
            r.restore_cwd()


# ----------------------------------------------------- archived for EBS

def test_archiving_an_ebs_volume_snapshots_first_and_destroys_it(prepared):
    root, make = prepared
    _undeclare_instance(root, "test2")                      # test2 attaches mnt_data (N21: unattached only)
    _record(root, "mnt_data", "active", {"builder": "aws-ebs", "type": "ebs"})
    _set_storage_state(root, "mnt_data", "archived")
    run = make()
    summary = run.run(["storage"], apply=True)
    assert summary.ok, summary.validation_errors or summary.error
    lines = [ln for ln in command_lines((run.generated / "storage" / "run-storage.sh").read_text())
             if ln.split('"')[1] == "aws-ebs/storage-generation"]
    archive = next(i for i, ln in enumerate(lines) if "bash archive-mnt_data.sh" in ln)
    plan = next(i for i, ln in enumerate(lines) if "plan -input=false" in ln)
    assert archive < plan
    assert "--allow-destroy module.storage_mnt_data" in next(ln for ln in lines if "gate-plan" in ln)
    body = (run.generated / "storage" / "aws-ebs" / "storage-generation" / "archive-mnt_data.sh").read_text()
    assert 'aws ec2 create-snapshot --region "us-east-2" --profile "noaa"' in body
    assert "Key=Name,Value=csis-mnt-data-archive" in body and "wait snapshot-completed" in body
    assert "already exists" in body                        # idempotent across attempts
    tf = "\n".join(p.read_text() for p in (run.generated / "storage" / "aws-ebs").rglob("*.tf"))
    assert 'module "storage_mnt_data"' not in tf and "ARCHIVED" in tf
    from cs_image_system.contract.lifecycles import Lifecycle
    from cs_image_system.engine.read_models import record_storage_transitions
    run.ctx.config["apply_storage"] = ["aws-east2-runtime"]
    record_storage_transitions(run.ctx, Lifecycle.STORAGE)
    entry = run.ctx.meta_state.storage_states()["mnt_data"]
    assert entry["state"] == "archived" and entry["facts"]["archive"] == "csis-mnt-data-archive"


def test_restoring_an_ebs_volume_creates_it_from_the_snapshot_then_deletes_it(prepared):
    root, make = prepared
    _record(root, "mnt_data", "archived", {"builder": "aws-ebs", "type": "ebs", "archive": "csis-mnt-data-archive"})
    run = make()                                            # declared active (the fixture)
    run.ctx.config["apply_storage"] = ["aws-east2-runtime"]
    summary = run.run(["storage"], apply=True)
    assert summary.ok, summary.validation_errors or summary.error
    tf = "\n".join(p.read_text() for p in (run.generated / "storage" / "aws-ebs").rglob("*.tf"))
    assert 'snapshot_name = "csis-mnt-data-archive"' in tf
    lines = [ln for ln in command_lines((run.generated / "storage" / "run-storage.sh").read_text())
             if ln.split('"')[1] == "aws-ebs/storage-generation"]
    apply_i = next(i for i, ln in enumerate(lines) if "apply -input=false tfplan" in ln)
    restore = next(i for i, ln in enumerate(lines) if "bash restore-mnt_data.sh" in ln)
    assert restore > apply_i
    body = (run.generated / "storage" / "aws-ebs" / "storage-generation" / "restore-mnt_data.sh").read_text()
    assert "delete-snapshot" in body and "csis-mnt-data-archive" in body
    assert "--allow-destroy" not in next(ln for ln in lines if "gate-plan" in ln)


def test_destroying_an_archived_ebs_volume_deletes_the_archive_and_whitelists_nothing(prepared):
    root, make = prepared
    _undeclare_instance(root, "test2")
    _record(root, "mnt_data", "archived", {"builder": "aws-ebs", "type": "ebs", "archive": "csis-mnt-data-archive"})
    _set_storage_state(root, "mnt_data", "destroyed")
    run = make()
    summary = run.run(["storage"], apply=True)
    assert summary.ok, summary.validation_errors or summary.error
    lines = [ln for ln in command_lines((run.generated / "storage" / "run-storage.sh").read_text())
             if ln.split('"')[1] == "aws-ebs/storage-generation"]
    assert any("bash unarchive-mnt_data.sh" in ln for ln in lines)
    assert "--allow-destroy" not in next(ln for ln in lines if "gate-plan" in ln)   # the volume is already gone
    body = (run.generated / "storage" / "aws-ebs" / "storage-generation" / "unarchive-mnt_data.sh").read_text()
    assert 'aws ec2 delete-snapshot --region "us-east-2" --profile "noaa"' in body
    assert "Name=tag:Name,Values=csis-mnt-data-archive" in body                # the archive, by its Name tag


def test_archived_ebs_lookup_expects_the_snapshot_not_the_volume(prepared, monkeypatch):
    root, make = prepared
    _record(root, "mnt_data", "archived", {"builder": "aws-ebs", "type": "ebs", "archive": "csis-mnt-data-archive"})
    run = make()

    class FakeEC2:
        def __init__(self, snaps):
            self.snaps, self.calls = snaps, []

        def describe_snapshots(self, **kw):
            self.calls.append(("snapshots", kw)); return {"Snapshots": self.snaps}

        def describe_volumes(self, **kw):
            self.calls.append(("volumes", kw)); return {"Volumes": []}
    ec2 = FakeEC2([{"SnapshotId": "snap-1", "State": "completed", "VolumeSize": 100,
                    "Tags": [{"Key": "Name", "Value": "csis-mnt-data-archive"}]}])
    from cs_image_system.aws_tofu_ebs_instance_plugin import tf_storage_builder
    monkeypatch.setattr(tf_storage_builder, "aws_client", lambda service, cfg: ec2)   # patched where it is read (a top-level import)
    builder = run.ctx.storage_builders["aws-ebs"]
    storage = next(s for s in run.ctx.storages if s.get_name() == "mnt_data")
    rec = builder._lookup(storage)
    assert rec == {"id": "snap-1", "state": "archived", "size": 100, "archive": "snap-1", "snapshot_state": "completed",
                   "tags": {"Name": "csis-mnt-data-archive"}}
    assert ec2.calls[0][0] == "snapshots" and ec2.calls[0][1]["Filters"][0]["Values"] == ["csis-mnt-data-archive"]
    assert builder._lookup(storage) is not None and not any(c[0] == "volumes" for c in ec2.calls)
    ec2.snaps = []
    assert builder._lookup(storage) is None                 # archive gone: HARD missing for the state query


# ------------------------------------------------------ data lifecycles

def test_declared_lifecycles_reach_the_modules_and_the_read_model(prepared):
    root, make = prepared
    run = make()                                            # the fixture declares both
    summary = run.run(["storage"], apply=False)
    assert summary.ok, summary.validation_errors or summary.error
    s3 = "\n".join(p.read_text() for p in (run.generated / "storage" / "aws-s3").rglob("*.tf"))
    assert 'lifecycle_rules = [{' in s3 and '"storage_class" = "STANDARD_IA"' in s3 and '"transition_days" = 30' in s3
    efs = "\n".join(p.read_text() for p in (run.generated / "storage" / "aws-efs").rglob("*.tf"))
    assert 'transition_to_ia = "AFTER_30_DAYS"' in efs
    rm = run.ctx.meta_state.storage_read_model()["storages"]
    assert rm["default-bucket"]["lifecycle"] == {"transition_days": 30, "storage_class": "STANDARD_IA"}
    assert rm["efs-storage"]["lifecycle"] == {"ia_days": 30} and rm["mnt_data"]["lifecycle"] == {}


def test_lifecycle_declarations_are_validated_per_builder(prepared):
    root, make = prepared
    _set_storage_lifecycle(root, "mnt_data", {"ia_days": 30})               # EBS: no data lifecycle
    _set_storage_lifecycle(root, "default-bucket", {"transition_days": 30, "storage_class": "TAPE", "nope": 1})
    _set_storage_lifecycle(root, "efs-storage", {"ia_days": 45})
    run = make()
    summary = run.run(["storage"], apply=False)
    assert not summary.ok
    errs = "\n".join(summary.validation_errors)
    assert "'mnt_data'" in errs and "data lifecycle" in errs and "does not realize" in errs
    assert "unknown lifecycle keys ['nope']" in errs and "storage_class must be one of" in errs
    assert "lifecycle.ia_days must be one of" in errs
    _set_storage_lifecycle(root, "mnt_data", None)
    _set_storage_lifecycle(root, "default-bucket", {"expire_days": 0})
    _set_storage_lifecycle(root, "efs-storage", None)
    run = make()
    summary = run.run(["storage"], apply=False)
    assert not summary.ok and any("expire_days must be a positive int" in e for e in summary.validation_errors)
