# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The bake user on AWS: the AWS runtime's family defaults resolve as they
always baked; an OS builder's ``config_username`` beats the AWS runtime
model's own ``ssh_username``, which is the fallback for one naming none; and
the AWS packer source emits what the resolver answers, with no fallback of
its own.

Carried from cs-image-system-3's ``tests/test_bake_user.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the three fields, the image entry's user, the refusal of nothing to
name a user) are the core's and stay there, proven on docker.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from family import copy_config, load_context, stub_environment


def _edit(path: Path, fn) -> None:
    data = yaml.safe_load(path.read_text())
    fn(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False))


def _osb(data: dict, name: str) -> dict:
    return next(o for o in data["os_builders"] if o["name"] == name)


def _runtime(data: dict, name: str) -> dict:
    return next(r for r in data["runtime_builders"] if r["name"] == name)


def _ctx(root: Path, monkeypatch) -> Any:
    stub_environment(monkeypatch)
    return load_context(root)


def _resolve(ctx: Any, image_name: str, runtime: str) -> str:
    from cs_image_system.base.bake_user import entry_for_runtime, resolve_bake_user, resolve_for_entry
    if image_name in ctx.os_builders:
        osb = ctx.os_builders[image_name]
        return resolve_for_entry(ctx, osb, entry_for_runtime(ctx, osb, runtime), runtime)
    return resolve_bake_user(ctx, ctx.images_map[image_name], runtime)


def test_the_aws_family_defaults_resolve_as_they_always_baked(tmp_path: Path, monkeypatch):
    """AWS-only (specification 007): the AWS runtime's own family defaults."""
    ctx = _ctx(copy_config(tmp_path), monkeypatch)
    assert _resolve(ctx, "basic-rhel-9", "aws-east2-runtime") == "ec2-user"   # family default
    assert _resolve(ctx, "my-deb-12", "aws-east2-runtime") == "admin"
    assert _resolve(ctx, "imgfile-data-science", "aws-east2-runtime") == "admin"




def test_config_username_is_read_and_beats_the_runtimes_ssh_username(tmp_path: Path, monkeypatch):
    """AWS-only (specification 007): the AWS runtime model's own
    ``ssh_username``; T040 carries it. The core rule (a runtime's user is the
    bake user unless the OS builder names one) is proven on the cloud double,
    ``packages/system/tests/test_cloud_double_runtime_rules.py``."""
    root = copy_config(tmp_path)
    _edit(root / "cfg" / "os-builders.yml", lambda d: _osb(d, "basic-rhel-9").update(config_username="cloud-user"))
    _edit(root / "cfg" / "runtime-builders.yml",
          lambda d: _runtime(d, "aws-east2-runtime").update(ssh_username="runtime-user"))
    ctx = _ctx(root, monkeypatch)
    assert _resolve(ctx, "basic-rhel-9", "aws-east2-runtime") == "cloud-user"
    # an OS builder without config_username falls to the runtime's user
    assert _resolve(ctx, "basic-rh-10", "aws-east2-runtime") == "runtime-user"



def test_the_resolver_is_what_the_source_emits(tmp_path: Path, monkeypatch):
    """The packer source no longer carries its own fallback.

    AWS-only (specification 007): it reads the AWS family's packer source."""
    import inspect

    from cs_image_system.aws_runtime import aws_packer_source
    src = inspect.getsource(aws_packer_source)
    assert "resolve_bake_user(" in src and "model.ssh_username" not in src, aws_packer_source.__name__
