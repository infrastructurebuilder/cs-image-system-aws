# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS instance root's own security group: it carries the
configuration's tag; and a root with nothing declared but state recorded
is emitted empty, with no security group, and the gate may let the group
go (a root that never existed is not emitted).

Carried from cs-image-system-3's ``tests/test_instance_roots.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the empty root on docker, the plan-only ephemeral, the tfvars only
the instance-image lifecycle writes) are the core's and stay there.
"""
from __future__ import annotations

from family import FixtureRun, command_lines, tree


def _aws_instance_builder(ctx):
    from cs_image_system.aws_tofu_ebs_instance_plugin.tf_instance_builder import TofuInstanceBuilder
    return next(b for b in ctx.instance_builders.values() if isinstance(b, TofuInstanceBuilder))



# AWS-only (specification 007): the AWS root's own security group and its tag; T040 carries it.
def test_the_security_group_carries_the_configuration_tag(tmp_path, monkeypatch):
    run = FixtureRun(tmp_path, monkeypatch)
    try:
        assert run.run(["instance-image"], apply=False).ok
        gb = _aws_instance_builder(run.ctx)
        tf = tree(run.generated / "instance-image" / gb.name / "instance-generation")
        root = next(v for k, v in tf.items() if k.endswith("-instance-generation.tf"))
        assert 'csis_config = "cs-image-action-test"' in root
    finally:
        run.restore_cwd()


# AWS-only (specification 007): the security group the AWS root lets go; T040 carries it. The core
# rule (an empty root is emitted while its state is recorded) is proven on docker in cs-image-system-3.
def test_a_root_with_nothing_declared_but_state_is_emitted_empty_and_lets_its_group_go(tmp_path, monkeypatch):
    """With `instances: []` after a decommission, no instance root was once
    emitted, and the security group stood in AWS and in the root's state with
    nothing to plan it."""
    probe = FixtureRun(tmp_path / "probe", monkeypatch)
    try:
        gb = _aws_instance_builder(probe.ctx)
        ws = gb.name
        mine = [i.get_name() for i in gb._instances]
    finally:
        probe.restore_cwd()
    run = FixtureRun(tmp_path / "run", monkeypatch, undeclare=[f"instance:{n}" for n in mine])
    try:
        ms = run.ctx.meta_state
        assert not _aws_instance_builder(run.ctx)._instances
        # no state recorded: a root that never existed is not emitted
        assert run.run(["instance-image"], apply=False).ok
        assert not (run.generated / "instance-image" / ws).exists()
        # the root's state is recorded: it is emitted, empty, and the gate may let the group go
        ms.record_state_locations({ws: {"backend": "local", "settings": {}}}, "r0")
        assert run.run(["instance-image"], apply=False).ok
        tf = tree(run.generated / "instance-image" / ws / "instance-generation")
        root = next(v for k, v in tf.items() if k.endswith("-instance-generation.tf"))
        assert 'resource "aws_security_group"' not in root
        assert not [k for k in tf if "instance-" in k and k.endswith(".tf") and "generation.tf" not in k]
        cmds = command_lines((run.generated / "instance-image" / "run-instance-image.sh").read_text())
        gate = next(c for c in cmds if "gate-plan" in c and f"{ws}/instance-generation" in c)
        assert "--allow-destroy aws_security_group.csis_instances" in gate, gate
    finally:
        run.restore_cwd()


