# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The amazon-ebs packer source a bake is emitted from: the AWS runtime's
``ena_support``/``sriov_support`` reach it when declared; its
``security_group_ids`` is refused by the AWS runtime model; an entry's disk
size is the bake disk and the source's ``volume_size``.

Carried from cs-image-system-3's ``tests/test_bake_sources.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases are the core's (the entry's own query, ``image_id`` pins,
``image_name`` refused, the entry's config, image variables, packer
quoting) and stay there, proven on docker.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from family import FixtureRun, copy_config, load_context, stub_environment


def _edit(path: Path, fn) -> None:
    data = yaml.safe_load(path.read_text())
    fn(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False))


def _runtime(data: dict, name: str) -> dict:
    return next(r for r in data["runtime_builders"] if r["name"] == name)


def _osb_entry(data: dict, osb: str, image_builder: str) -> dict:
    """The OS builder's entry for an image builder; basic-rhel-9's only entry
    names it as `default`, so the first entry stands in for it."""
    o = next(x for x in data["os_builders"] if x["name"] == osb)
    return next((e for e in o["runtimes"] if e.get("image_builder") == image_builder), o["runtimes"][0])


def test_ena_and_sriov_reach_the_amazon_ebs_source_when_declared(tmp_path: Path, monkeypatch):
    """AWS-only (specification 007): the AWS runtime's own fields in its amazon-ebs source."""
    root = copy_config(tmp_path)
    _edit(root / "cfg" / "runtime-builders.yml",
          lambda d: _runtime(d, "aws-east2-runtime").update(ena_support=True, sriov_support=False))
    run = FixtureRun(tmp_path, monkeypatch, config_root=root)
    try:
        assert run.run(["base-image"], apply=False).ok
        src = "".join(p.read_text() for p in run.generated.rglob("*source*.pkr.hcl") if "pckr-ebs-ans" in str(p))
        assert "ena_support = true" in src and "sriov_support = false" in src, src[:400]
    finally:
        run.restore_cwd()


def test_security_group_ids_is_refused(tmp_path: Path, monkeypatch):
    """AWS-only (specification 007): the refusal is the AWS runtime model's own."""
    root = copy_config(tmp_path)
    _edit(root / "cfg" / "runtime-builders.yml",
          lambda d: _runtime(d, "aws-east2-runtime")["networking"].update(security_group_ids=["sg-1"]))
    stub_environment(monkeypatch)
    with pytest.raises(Exception) as exc:
        load_context(root)
    assert "security_group_ids" in str(exc.value)


def test_the_entry_disk_size_reaches_the_amazon_ebs_source(tmp_path: Path, monkeypatch):
    """AWS-only (specification 007): the original of cs-image-system-3's
    docker case (``test_the_entry_disk_size_is_the_bake_disk_and_the_fingerprints``),
    whose amazon-ebs ``volume_size`` line is the AWS family's own emission."""
    from cs_image_system.base.lineage import bake_disk_size
    root = copy_config(tmp_path)
    _edit(root / "cfg" / "os-builders.yml",
          lambda d: _osb_entry(d, "basic-rhel-9", "pckr-ebs-ans").update(default_primary_disk_size=150))
    run = FixtureRun(tmp_path, monkeypatch, config_root=root)
    try:
        ctx = run.ctx
        rhel9 = ctx.os_builders["basic-rhel-9"]
        assert bake_disk_size(ctx, rhel9, "aws-east2-runtime") == 150
        assert bake_disk_size(ctx, ctx.os_builders["basic-rh-10"], "aws-east2-runtime") == 200   # the OS builder's
        assert run.run(["base-image"], apply=False).ok
        src = "".join(p.read_text() for p in run.generated.rglob("*source-basic-rhel-9*.pkr.hcl"))
        assert "volume_size           = 150" in src or "volume_size = 150" in src, src
    finally:
        run.restore_cwd()

