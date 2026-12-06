# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The S3 state backend's locations, and reads across two backend TYPES.

Every root resolves a location the run records (the S3 record's own
fields: bucket, key, region, encrypt, lockfile, profile) and the emission
carries; the instance root on one S3 backend reads storage state on the
other; a root on the core's ``local`` backend is recorded with its path
and read by the S3 instance root across types; the chain lets a root name
its own backend of another type over its runtime's; and one name under
two backend types is two locations, not a collision.

Carried from cs-image-system-3's ``tests/test_state_locations.py``
(specification 007, T040), its four AWS-only cases, every assertion kept.
There the shared fixture's docker roots and its ``local-dev`` backend
were the local side of the cross-type cases; this fixture has neither, so
a case that needs a local backend declares ``local-dev`` in its own copy
(as the shared fixture did: ``type: local``, ``path: state``) and binds one
of the family's own roots to it, and the chain's silent-runtime rung is a
storage root moved onto ``aws-east1``, a runtime that names no backend. The
core's rules (collisions, the resolution chain on local backends, the move
guard, the migration) stay in cs-image-system-3.
"""
from __future__ import annotations

from pathlib import Path

import yaml
from family import FixtureRun, copy_config

EAST1 = "s3://my-east1-tfstate-bucket/statefiles/csia"
#: the fixture's default backend
S3_DEFAULT = "s3-east2"
#: the core's local backend a case declares in its own copy
LOCAL_DEV = "local-dev"
#: a runtime of the fixture that names no backend of its own
SILENT_RUNTIME = "aws-east1"


def _errors(ctx) -> list[str]:
    from cs_image_system.tofu_roots.hooks import state_location_problems
    return [str(e) for e in state_location_problems(ctx)]


def _records(run: FixtureRun) -> dict[str, dict]:
    return yaml.safe_load((run.meta_state / "state-locations.yaml").read_text())["workspaces"]


def _declare_local_dev(root: Path) -> Path:
    """The core's ``local`` backend (directory ``state``) in the copy, as
    the shared fixture declared it; not the default."""
    (root / "cfg" / "state-backends-3.yml").write_text(yaml.safe_dump(
        {"state_backends": [{"name": LOCAL_DEV, "type": "local", "path": "state"}]}, sort_keys=False))
    return root


def _rebind_storage(root: Path, backend: str) -> None:
    p = root / "cfg" / "storage-builders.yml"
    p.write_text(p.read_text().replace("state_configuration: s3-east1", f"state_configuration: {backend}"))


def _edit_builder(root: Path, kind: str, name: str, **fields) -> None:
    """In the copy at ``root``, update the ``kind`` (``runtime``, ``storage``
    or ``instance``) builder ``name`` with ``fields``."""
    p = root / "cfg" / f"{kind}-builders.yml"
    d = yaml.safe_load(p.read_text())
    next(b for b in d[f"{kind}_builders"] if b["name"] == name).update(fields)
    p.write_text(yaml.safe_dump(d, sort_keys=False))


def test_every_root_resolves_a_location_the_run_records_and_the_emission_carries(tmp_path, monkeypatch):
    fixture_run = FixtureRun(tmp_path, monkeypatch)
    assert _errors(fixture_run.ctx) == []
    assert fixture_run.run("all", apply=False).ok
    rec = _records(fixture_run)
    assert set(rec) >= {"aws-ebs", "aws-efs", "aws-s3", "open-tofu"}
    assert rec["aws-ebs"] == {"backend": "s3-east1", "type": "s3", "location": f"{EAST1}/aws_ebs.tfstate",
                              "bucket": "my-east1-tfstate-bucket", "key": "statefiles/csia/aws_ebs.tfstate",
                              "region": "us-east-1", "encrypt": True, "use_lockfile": True, "profile": "noaa",
                              "run": fixture_run.ctx.run_id}
    assert rec["open-tofu"]["bucket"] == "noaa-ioos-cloud-sandbox-tfstate"      # own value: s3-east2
    # the cross-backend read: the instance root (backend A) reads storage state in backend B
    inst = fixture_run.generated / "instance-image" / "open-tofu" / "instance-generation"
    root = (inst / "open-tofu-instance-generation.tf").read_text()
    assert 'bucket = "my-east1-tfstate-bucket"' in root and 'key = "statefiles/csia/aws_ebs.tfstate"' in root
    assert 'bucket = "noaa-ioos-cloud-sandbox-tfstate"' in (inst / "open-tofu-instance-generation.tfbackend.hcl").read_text()


def test_a_local_root_is_recorded_read_across_types_and_named_in_its_runner_script(tmp_path, monkeypatch):
    """A root on the local backend, through a root that is not identity's:
    the EBS storage root binds the local backend (in the shared fixture, the
    docker volume root inherited it from its runtime); its record carries
    the path from the root's phase directory; the AWS instance root (s3)
    reads its state across types; the storage runner script names its
    location in its header."""
    root = _declare_local_dev(copy_config(tmp_path))
    _edit_builder(root, "storage", "aws-ebs", state_configuration=LOCAL_DEV)
    fixture_run = FixtureRun(tmp_path, monkeypatch, config_root=root)
    assert _errors(fixture_run.ctx) == []
    assert fixture_run.run("all", apply=False).ok
    rec = _records(fixture_run)
    assert set(rec) >= {"aws-ebs", "aws-efs", "aws-s3", "open-tofu"}
    assert rec["aws-ebs"] == {"backend": "local-dev", "type": "local",
                              "location": "local://state/aws_ebs.tfstate",
                              "path": "../../../../state/aws_ebs.tfstate",
                              "run": fixture_run.ctx.run_id}                          # on disk
    assert rec["open-tofu"]["type"] == "s3"
    tf = (fixture_run.generated / "instance-image" / "open-tofu" / "instance-generation"
          / "open-tofu-instance-generation.tf").read_text()
    assert 'backend = "local"' in tf and 'path = "../../../../state/aws_ebs.tfstate"' in tf
    header = (fixture_run.generated / "storage" / "run-storage.sh").read_text()
    assert "# state: workspace aws-ebs -> local://state/aws_ebs.tfstate" in header


def test_the_chain_lets_a_root_name_its_own_backend_of_another_type(tmp_path, monkeypatch):
    """The chain's three rungs on the storage and instance roots alone: a
    root naming its own backend of a different type wins over its runtime's,
    a root inheriting its runtime's, a root whose runtime is silent falling
    through to the default."""
    root = _declare_local_dev(copy_config(tmp_path))
    _rebind_storage(root, "default")                              # the storage roots say nothing of their own
    _edit_builder(root, "storage", "aws-s3", state_configuration=LOCAL_DEV)
    _edit_builder(root, "storage", "aws-efs", runtime=SILENT_RUNTIME)    # the shared fixture's docker-volume rung
    p = root / "cfg" / "runtime-builders.yml"
    d = yaml.safe_load(p.read_text())
    for rt in d["runtime_builders"]:
        rt.pop("state_configuration", None)
    next(rt for rt in d["runtime_builders"] if rt["name"] == "aws-east2-runtime")["state_configuration"] = "s3-east1"
    p.write_text(yaml.safe_dump(d, sort_keys=False))
    fixture_run = FixtureRun(tmp_path, monkeypatch, config_root=root)
    assert _errors(fixture_run.ctx) == []
    assert fixture_run.run(["storage", "instance-image"], apply=False).ok
    rec = _records(fixture_run)
    assert rec["aws-s3"]["backend"] == "local-dev" and rec["aws-s3"]["type"] == "local"   # its own, over its runtime's
    assert rec["aws-ebs"]["backend"] == "s3-east1"                # inherited from aws-east2-runtime
    assert rec["aws-efs"]["backend"] == S3_DEFAULT                # aws-east1 is silent: the default
    assert rec["open-tofu"]["backend"] == S3_DEFAULT              # names its own


def test_the_same_name_under_two_types_is_not_a_collision_but_two_roots_on_one_directory_are():
    from cs_image_system.aws_state_plugin.tf_s3_state_models import S3_KIND
    from cs_image_system.hashicorp_utils.collector import BackendRegistration, TerraformCollector
    from cs_image_system.local_state_plugin.local_state_models import LOCAL_KIND
    col = TerraformCollector()
    col.reset()
    try:
        col.register_backend(BackendRegistration(
            name="s3-east2", type="s3", kind=S3_KIND, is_default=True,
            settings={"bucket": "b", "region": "us-east-2", "key_prefix": "state/", "encrypt": False,
                      "use_lockfile": True, "profile": None}))
        col.register_backend(BackendRegistration(name="local-dev", type="local", kind=LOCAL_KIND,
                                                 settings={"path": "state"}))
        col.set_backend("ws", "s3-east2")
        col.set_backend("ws-local", "local-dev")
        locations = col.state_locations()
        assert str(locations["ws"]) == "s3://b/state/ws.tfstate" and str(locations["ws-local"]) == "local://state/ws_local.tfstate"
        col.set_backend("other", "local-dev")
        col.validate_state_locations()                                   # different files: fine
        col.set_backend("ws_local", "local-dev")                         # collapses to ws_local.tfstate
        assert col.state_collisions(col.state_locations()) == [
            "workspaces ws-local, ws_local would share the state object local://state/ws_local.tfstate"]
    finally:
        col.reset()
