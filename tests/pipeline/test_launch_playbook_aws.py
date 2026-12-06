# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The launch-parameter ansible emitter says what the cloud-init user-data
template says for the AWS storages: an EBS device and its group's private
subtree, EFS's access point, runtime values by reference only; and the
tree's launch variables are the AWS storages' (``ebs``, ``efs``), in
declaration order, between the group's gid and the enrollment token.

Carried from cs-image-system-3's ``tests/test_launch_playbook.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the docker container's renderings, a declared enrollment kind, the
inventory, the emitter's purity, a storage builder's own blocks) are the
core's and stay there, proven on docker and the cloud double.
"""
from __future__ import annotations

import yaml
from family import FixtureRun

from cs_image_system.base import launch_params
from cs_image_system.contract.launch_vocabulary import ENROLLMENT_TOKEN_VARIABLE
from cs_image_system.engine import ansible_launch


def _params(run: FixtureRun, runtime: str | None = None) -> dict[str, dict]:
    """Every instance's launch parameters; with ``runtime``, that runtime's alone."""
    ctx = run.ctx
    return {i.get_name(): launch_params.compute_launch_params(ctx, i) for i in ctx.instances
            if runtime is None or str(i.runtime) == runtime}



def test_the_aws_storages_playbook_mirrors_user_data(tmp_path, monkeypatch):
    """AWS-only (specification 007, T040): the AWS storages' branches (an
    EBS device and its group subtree, EFS's access_point_id), over every
    instance of the fixture. The rule is proven on docker and the cloud
    double."""
    run = FixtureRun(tmp_path, monkeypatch)
    try:
        summary = run.run(["identity", "storage", "base-image", "instance-image"], apply=False)
        assert summary.ok, summary.error
        params = _params(run)
        assert params
        for name, p in params.items():
            ud = launch_params.user_data_template(p, run.ctx)
            play = yaml.safe_load(ansible_launch.launch_playbook(p, name, run.ctx))[0]
            assert play["hosts"] == name and play["become"] is True
            names = " ".join(t["name"] for t in play["tasks"])
            for m in p["mounts"]:
                # every mount decision appears in both renderings
                assert m["mount_point"] in ud and m["mount_point"] in names
                if m["type"] == "ebs":
                    assert m["device"] in ud and m["device"] in names
                    if p["group"]:
                        assert f"{m['mount_point']}/{p['group']}" in ud
                        sub = next(t for t in play["tasks"] if t["name"].startswith("private subtree"))
                        assert sub["ansible.builtin.file"]["group"] == "{{ group_gid }}"
                if m["type"] == "efs":
                    assert "access_point_id" in ud and any("access_point_id" in str(t) for t in play["tasks"])
            if (p.get("enrollment") or {}).get("enrollment") == "sftd-token":
                assert "enrollment.token" in ud
                tok = next(t for t in play["tasks"] if "enrollment token" in t["name"])
                assert tok["no_log"] is True and "enrollment_token" in tok["ansible.builtin.copy"]["content"]
            # runtime values by reference only (extra-vars), never literals
            text = ansible_launch.launch_playbook(p, name, run.ctx)
            if p["group"] and any(m["type"] == "ebs" for m in p["mounts"]):
                assert "{{ group_gid }}" in text
            if (p.get("enrollment") or {}).get("enrollment") == "sftd-token":
                assert "{{ enrollment_token }}" in text
            assert not any(v.isdigit() and len(v) >= 5 for v in text.replace("'", " ").split())
    finally:
        run.restore_cwd()


STUB_KIND = "stub-enrollment"


def test_the_fixture_tree_lists_its_storage_variables_in_declaration_order(tmp_path, monkeypatch):
    """AWS-only (specification 007, T040): the AWS storages' launch variables
    (ebs, efs). The rule is proven on the cloud double (a disk and a share),
    in ``packages/system/tests/test_cloud_double_launch_and_capabilities.py``."""
    run = FixtureRun(tmp_path, monkeypatch)
    try:
        names = launch_params.launch_variables(run.ctx)
        # the token variable is read from the contract, as the type check here requires (the same value)
        assert names[0] == "group_gid" and names[-1] == ENROLLMENT_TOKEN_VARIABLE
        # the kinds that read values at launch, as the tree declares them
        declared = [v for b in run.ctx.storage_builders.values() for v in b.launch_variables()]
        assert declared and list(names[1:-1]) == declared
        assert set(declared) == {"ebs", "efs"}, "the frozen fixture: a block store and a shared filesystem"
    finally:
        run.restore_cwd()
