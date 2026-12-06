# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""Detach on AWS: dropping a storage from a launched AWS instance's
declaration whitelists the destroy of the AWS instance root's attachment,
a resource of its own (``aws_volume_attachment``), and the gate requires
the unmount's receipt.

Carried from cs-image-system-3's ``tests/test_detach.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the detach rule, the receipt, the operator's confirmation, the
unmount over the runtime's session, the pending record) are the core's and
stay there, proven on docker. This file's ``prepared`` is that file's own
(a plain copy of the fixture), not this suite's conftest one.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from family import FixtureRun, command_lines, copy_config

AWS_ROOT = "open-tofu/instance-generation"


def _launched_with_params(root: Path, name: str, build: str, params: dict) -> None:
    ms = root / "meta-state"
    ms.mkdir(exist_ok=True)
    p = ms / "launch-params.yaml"
    data = yaml.safe_load(p.read_text()) if p.exists() else {}
    data.setdefault("instances", {})[name] = {**params, "build": build, "launched": True, "launched_run": "r0"}
    p.write_text(yaml.safe_dump(data, sort_keys=True))
    pins = ms / "pins.yaml"
    d = yaml.safe_load(pins.read_text()) if pins.exists() else {"images": {}, "instances": {}, "upgrades": []}
    d.setdefault("instances", {})[name] = build
    pins.write_text(yaml.safe_dump(d, sort_keys=True))


def _drop_mount(root: Path, instance: str, storage: str) -> None:
    p = root / "instances" / "instances.yaml"
    d = yaml.safe_load(p.read_text())
    for i in d["instances"]:
        if i["name"] == instance:
            i["storages"] = [s for s in (i.get("storages") or []) if s.get("name") != storage]
    p.write_text(yaml.safe_dump(d, sort_keys=False))


def _lines_in(script: str, workspace: str) -> list[str]:
    return [ln for ln in command_lines(script) if ln.split('"')[1] == workspace]


@pytest.fixture
def prepared(tmp_path: Path, monkeypatch):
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


def _record_current_mounts(run: FixtureRun, root: Path, name: str, build: str) -> list[dict]:
    """Seed the launch record from what the tree computes NOW (so only the
    later declaration change differs)."""
    from cs_image_system.base.launch_params import compute_launch_params
    inst = next(i for i in run.ctx.instances if i.get_name() == name)
    params = compute_launch_params(run.ctx, inst)
    _launched_with_params(root, name, build, params)
    return params["mounts"]


def test_aws_detach_whitelists_the_attachment_resource(prepared):
    """AWS-only (specification 007): the AWS instance root's attachment is a
    resource of its own (``aws_volume_attachment``), so the detach
    whitelists its destroy."""
    root, make = prepared
    probe = make()
    _record_current_mounts(probe, root, "test2", "ami-dask-1")
    _drop_mount(root, "test2", "mnt_data")
    run = make()
    run.ctx.config["apply_instances"] = ["aws-east2-runtime"]
    summary = run.run(["instance-image"], apply=True, only=["none"])
    assert summary.ok, summary.validation_errors or summary.error
    gate = next(ln for ln in _lines_in((run.generated / "instance-image" / "run-instance-image.sh").read_text(), AWS_ROOT)
                if "gate-plan" in ln)
    assert "--allow-destroy module.instance_test2.aws_volume_attachment.this" in gate
    assert "--require-unmounted test2:mnt_data" in gate

