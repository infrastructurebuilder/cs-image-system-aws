# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""AWS's own marking of a released AMI: after a bake of the fixture's dask
image and its passing post-bake record, ``release`` with ``apply_release``
off writes only the deferred ``release --declared`` step, and with it on the
run's release script carries the AWS marking line (``aws ec2 create-tags``
with the runtime's region and profile, the release and series tags).

Carried from cs-image-system-3's ``tests/test_release_lifecycle.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (docker's release marking, the release gates) are the core's and stay
there, proven on docker.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from family import FixtureRun

INST_BUILD = Path("instance-image/pckr-ebs-ans/image-generation/block-000/pckr-ebs-ans-image-generation-block-000-build.pkr.hcl")



@pytest.fixture
def fixture_run(tmp_path, monkeypatch):
    run = FixtureRun(tmp_path, monkeypatch)
    yield run
    run.restore_cwd()


def _passed_post_bake(ms, build_id: str) -> None:
    """The AWS-only case's: the fixture's dask image declares tests.post_bake."""
    ms.record_image_test(build_id, {"ok": True, "run": "post-bake", "instance": "test2",
                                    "runtime": "aws-east2-runtime", "image": "imgfile-basic-dask", "time": "t", "checks": []})


def _bake(fixture_run, lifecycle, block_dir, amis):
    from cs_image_system.contract.lifecycle import ExecutionLifecyclePhase
    from cs_image_system.contract.lifecycles import Lifecycle
    (fixture_run.generated / block_dir / "manifest.json").write_text(json.dumps({"last_run_uuid": "u", "builds": [
        {"name": n, "packer_run_uuid": "u", "artifact_id": f"us-east-2:{a}"} for n, a in amis.items()]}))
    fixture_run.ctx.current_lifecycle = Lifecycle(lifecycle)
    fixture_run.ctx.image_builders["pckr-ebs-ans"].post_finalize_phase(ExecutionLifecyclePhase.IMAGE_GENERATION)
    fixture_run.ctx.current_lifecycle = None



def test_release_lifecycle_defers_artifact_marking_only_when_enabled(fixture_run):
    """AWS-only (specification 007, for T040): AWS's own marking line for
    a released AMI. The core's rule (artifact marking only under
    apply_release, `release --declared` always) is shown on docker in
    cs-image-system-3."""
    from cs_image_system.engine.release import release
    assert fixture_run.run(["instance-image"], apply=False).ok
    _bake(fixture_run, "instance-image", INST_BUILD.parent, {"imgfile-basic-dask": "ami-0dask0001"})
    _passed_post_bake(fixture_run.ctx.meta_state, "ami-0dask0001")   # dask declares post-bake tests
    release(fixture_run.ctx, "imgfile-basic-dask", "ami-0dask0001", model="secofs")
    assert fixture_run.run(["release"], apply=True).ok
    # the dask image declares `release:`, so the runner exists for the
    # deferred `release --declared` step; artifact marking still needs apply_release
    script0 = (fixture_run.generated / "release" / "run-release.sh").read_text()
    assert "release --declared" in script0 and "create-tags" not in script0   # apply_release off
    fixture_run.ctx.config["apply_release"] = True
    summary = fixture_run.run(["release"], apply=True)
    assert summary.ok and summary.apply["release"] == "dry-run"
    script = (fixture_run.generated / "release" / "run-release.sh").read_text()
    assert "aws ec2 create-tags --region us-east-2 --resources ami-0dask0001 --tags Key=csis_release,Value=secofs Key=csis_series,Value=imgfile-basic-dask --profile noaa" in script
