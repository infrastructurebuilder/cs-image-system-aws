# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""Capabilities in the AWS family's words: an AWS base image bakes its
storage types' packages (amazon-efs-utils, awscli; nothing for a type a
Debian base does not declare); the AWS session mechanism bakes the SSM agent
and puts the instance profile on the machine; the AWS root's launch carries
its own words (aws_ebs, /dev/xvdf) and wires the enrollment credential into
the module call; its launch parameters are immutable after launch, replaced
only by an explicit upgrade that replaces the attachment too; the AWS
instance module ignores AMI drift; and the SSM profile wins the bake when
both profiles are set.

Carried from cs-image-system-3's ``tests/test_capabilities.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was, over this family's fixture. The file's other
cases (the admin user, identity prerequisites and activation, keys, pins and
stamps, the core's launch parameters, decommissioning, the registry) are the
core's and stay there, proven on docker and the cloud double.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from family import FixtureRun, copy_config, module_path, tree


@pytest.fixture
def fixture_run(tmp_path, monkeypatch):
    run = FixtureRun(tmp_path, monkeypatch)
    yield run
    run.restore_cwd()


def _write_yaml(path: Path, data) -> None:
    path.write_text(yaml.safe_dump(data, sort_keys=False))


def _prepared(tmp_path, monkeypatch, mutate):
    root = copy_config(tmp_path)
    mutate(root)
    return FixtureRun(tmp_path, monkeypatch, config_root=root)




def _set_config(root: Path, **fields) -> None:
    p = root / "cfg" / "_config.yml"
    data = yaml.safe_load(p.read_text())
    data["config"].update(fields)
    _write_yaml(p, data)


def _set_runtime(root: Path, name: str, **fields) -> None:
    p = root / "cfg" / "runtime-builders.yml"
    data = yaml.safe_load(p.read_text())
    for rt in data["runtime_builders"]:
        if rt["name"] == name:
            rt.update(fields)
    _write_yaml(p, data)


def _aws_base_build(fixture_run) -> str:
    return (fixture_run.generated / "base-image" / "pckr-ebs-ans" / "image-generation" / "block-000"
            / "pckr-ebs-ans-image-generation-block-000-build.pkr.hcl").read_text()




# ----------------------------------------------------------- base images

def test_an_aws_base_image_bakes_its_storage_types_packages(fixture_run):
    """AWS-only (specification 007, T040): the AWS storage types' package
    words (amazon-efs-utils, awscli; nfs-common on Debian) on the AWS bases.
    The rule is proven on docker and the cloud double."""
    assert fixture_run.run(["base-image"], apply=False).ok
    build = _aws_base_build(fixture_run)
    # admin user with the public key, sudo, no password
    assert "useradd -m -s /bin/bash csisadmin" in build
    # the key is declared encrypted, so the EMISSION carries its
    # ciphertext; `materialize` puts the key itself in the private copy packer
    # builds from, and nothing in the committed tree holds it
    assert "ENC[age:" in build
    assert "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPlaceholderKey" not in build
    assert "NOPASSWD:ALL" in build
    # the declared identity type's prerequisites (posix: checked, dormant)
    assert "# identity type 'posix' prerequisites, dormant" in build
    # storage prerequisites for every declared type on rhel-8/9 ...
    assert "amazon-efs-utils" in build
    assert "awscli" in build
    # ... and nothing for the type my-deb-12 does not declare
    deb = build.split('only   = ["amazon-ebs.my-deb-12"]')
    deb_section = "".join(s.split("provisioner")[0] for s in deb[1:])
    assert "nfs-common" not in deb_section
    # activation NEVER happens on a base image
    assert "groupadd -g" not in build and "identity activation" not in build



def test_the_aws_session_mechanism_bakes_the_ssm_agent(tmp_path, monkeypatch):
    """AWS-only (specification 007, T040): the AWS runtime's session words
    (amazon-ssm-agent, iam_instance_profile)."""
    def mutate(root: Path):
        _set_config(root, admin_public_keys=[])
        for rt in ("aws-east2-runtime", "aws-east1", "west1"):
            _set_runtime(root, rt, session_mechanism="ssm", session_instance_profile="csis-session")
    run = _prepared(tmp_path, monkeypatch, mutate)
    try:
        summary = run.run(["base-image", "instance-image"], apply=False)
        assert summary.ok, summary.validation_errors
        build = _aws_base_build(run)
        assert "amazon-ssm-agent" in build
        assert "systemctl enable amazon-ssm-agent" in build
        inst = tree(run.generated / "instance-image" / "open-tofu" / "instance-generation")
        assert 'iam_instance_profile = "csis-session"' in inst["open-tofu-instance-generation-instance-test2.tf"]
        lp = yaml.safe_load((run.meta_state / "launch-params.yaml").read_text())
        assert lp["instances"]["test2"]["session"] == "ssm"
    finally:
        run.restore_cwd()



# ----------------------------------------------------- launch parameters

STUB_KIND = "stub-enrollment"


def _declare_stub_kind(monkeypatch) -> None:
    """A plugin's declared enrollment kind, registered the way the system
    registers one (``loader.register_declared_kinds``), in a registry
    of the test's own."""
    from cs_image_system.contract import enrollment
    from cs_image_system.contract.enrollment import EnrollmentKind
    from cs_image_system.contract.launch_vocabulary import ENROLLMENT_TOKEN_VARIABLE as TOKEN
    from cs_image_system.contract.metadata import PluginMetadata
    from cs_image_system.engine import loader
    monkeypatch.setattr(enrollment, "_KINDS", dict(enrollment._KINDS))
    kind = EnrollmentKind(
        STUB_KIND,
        script_lines=lambda p: [f"# stub enrollment for {p['group']}",
                                f"printf '%s' '${{{TOKEN}}}' > /var/lib/stub/enrollment"],
        ansible_tasks=lambda p: [{"name": "stub enrollment token", "no_log": True,
                                  "ansible.builtin.copy": {"dest": "/var/lib/stub/enrollment",
                                                           "content": "{{ " + TOKEN + " }}"}}])
    metadata = PluginMetadata(namespace="stub-identity", enrollment_kinds=(kind,))
    loader.register_declared_kinds((loader.DiscoveredPlugin("other", "stub-identity", "stub-identity",
                                                            lambda: metadata),))




def _posix_launch(tmp_path, monkeypatch) -> FixtureRun:
    """A fixture copy whose test2 is a machine of imgfile-posix (pxgroup,
    gid 3101) mounting mnt_data, the posix group builder issuing the
    declared stub kind at launch."""
    from cs_image_system.posix_identity_plugin.posix_builders import PosixGroupBuilder

    def mutate(root: Path) -> None:
        p = root / "instances" / "instances.yaml"
        data = yaml.safe_load(p.read_text())
        next(i for i in data["instances"] if i["name"] == "test2")["image"] = "imgfile-posix"
        _write_yaml(p, data)
        p = root / "storages" / "storage0.yaml"
        data = yaml.safe_load(p.read_text())
        next(s for s in data["storages"] if s["name"] == "mnt_data")["groups"] = ["pxgroup"]
        _write_yaml(p, data)
    _declare_stub_kind(monkeypatch)
    monkeypatch.setattr(PosixGroupBuilder, "launch_parameters",
                        lambda self, group: {"enrollment": STUB_KIND, "server_label": f"stub.group={group.get_name()}"})
    return _prepared(tmp_path, monkeypatch, mutate)


def test_aws_launch_parameters_with_a_declared_enrollment_kind_are_by_reference_and_recorded(
        tmp_path, monkeypatch):
    """AWS-only (specification 007, T040): the AWS root's launch, its words
    (aws_ebs, /dev/xvdf) and its own wiring of the credential into the
    module call (``var.enrollment_token``, which the neutral roots do not
    emit). The core's rule is proven on docker and the cloud double.

    The core's part of a launch, on a posix group whose builder issues a
    declared kind: the gid is the builder's answer (the number, no identity
    state), the volume and the credential are references, the kind's lines
    are rendered into the template before the completion marker, and the
    record carries the kind and no credential."""
    run = _posix_launch(tmp_path, monkeypatch)
    try:
        summary = run.run(["instance-image"], apply=False)
        assert summary.ok, summary.validation_errors
        inst = tree(run.generated / "instance-image" / "open-tofu" / "instance-generation")
        module = inst["open-tofu-instance-generation-instance-test2.tf"]
        assert 'templatefile("${path.module}/user-data-test2.sh.tftpl"' in module
        assert '"group_gid" = 3101' in module and "outputs.group_gids" not in module
        assert 'data.terraform_remote_state.aws_ebs.outputs.storage_mnt_data.volume_id' in module
        assert "var.enrollment_token" in module
        tpl = inst["user-data-test2.sh.tftpl"]
        assert "DEV='/dev/xvdf'" in tpl and "/mnt/data" in tpl
        assert "chgrp \"$GID\" '/mnt/data/pxgroup'" in tpl and "chmod 2770 '/mnt/data/pxgroup'" in tpl
        assert "# stub enrollment for pxgroup" in tpl
        assert tpl.index("printf '%s' '${enrollment_token}' > /var/lib/stub/enrollment") < tpl.index("launch-applied")
        root = inst["open-tofu-instance-generation.tf"]
        assert 'variable "enrollment_token"' in root and "sensitive = true" in root
        lp = yaml.safe_load((run.meta_state / "launch-params.yaml").read_text())
        rec = lp["instances"]["test2"]
        assert rec["group"] == "pxgroup" and rec["identity_type"] == "posix"
        assert rec["mounts"][0] == {"storage": "mnt_data", "type": "ebs", "builder": "aws-ebs",
                                    "mount_point": "/mnt/data", "group": "pxgroup", "share_mode": "2770",
                                    "public_read": False, "device": "/dev/xvdf"}
        assert rec["enrollment"] == {"enrollment": STUB_KIND, "server_label": "stub.group=pxgroup"}
        assert rec["launched"] is False
        assert "token" not in yaml.safe_dump(rec)
    finally:
        run.restore_cwd()



def test_aws_launch_parameters_are_immutable_after_launch(tmp_path, monkeypatch):
    """AWS-only (specification 007, T040): the AWS root's resource words
    (aws_instance, aws_volume_attachment)."""
    run = FixtureRun(tmp_path, monkeypatch)
    try:
        assert run.run(["instance-image"], apply=False).ok
        # simulate the apply that launched test2
        ms = run.ctx.meta_state
        rec = dict(ms.launch_params()["test2"])
        rec["launched"] = True
        rec["launched_run"] = "2026_08_01t00_00_00"
        ms.record_launch_params("test2", rec)
        # same parameters: fine
        assert run.run(["instance-image"], apply=False).ok
        # change the mount point -> hard failure
        p = run.config_root / "instances" / "instances.yaml"
        data = yaml.safe_load(p.read_text())
        data["instances"][1]["storages"][0]["mount_point"] = "/data"
        _write_yaml(p, data)
        run.restore_cwd()
        run2 = FixtureRun(tmp_path, monkeypatch, config_root=run.config_root)
        summary = run2.run(["instance-image"], apply=False)
        assert not summary.ok
        assert any("immutable" in e and "'test2'" in e for e in summary.validation_errors)
        # ... unless the instance is being replaced by an explicit upgrade
        run2.ctx.meta_state.move_pin("instance", "test2", "ami-0new", run2.ctx.run_id)
        assert run2.run(["instance-image"], apply=False).ok
        cmds = (run2.generated / "instance-image" / "run-instance-image.sh").read_text()
        assert "-replace=module.instance_test2.aws_instance.this" in cmds
        assert "--allow-destroy module.instance_test2.aws_instance.this" in cmds
        # the attachment binds the volume to the instance's id, so the replace
        # replaces it too; the gate refused exactly that live
        assert "--allow-destroy module.instance_test2.aws_volume_attachment.this" in cmds
        run2.restore_cwd()
    finally:
        run.restore_cwd()



def test_instance_module_keeps_original_image(fixture_run):
    """Belt and braces (DESIGN §3F5): the module ignores AMI drift.
    AWS-only (specification 007, T040): the AWS family's own module."""
    module = (module_path("aws_instance") / "main.tf").read_text()
    assert "ignore_changes = [ami, user_data]" in module
    assert 'resource "aws_volume_attachment"' in module


# ------------------------------------------------ the session profile and the registry

def test_the_ssm_profile_wins_the_bake_when_both_profiles_are_set(tmp_path: Path, monkeypatch):
    """AWS-only (specification 007, T040): the AWS runtime's two profiles."""
    root = copy_config(tmp_path)
    p = root / "cfg" / "runtime-builders.yml"
    data = yaml.safe_load(p.read_text())
    aws = next(r for r in data["runtime_builders"] if r["name"] == "aws-east2-runtime")
    assert aws.get("session_instance_profile"), "the fixture's AWS runtime declares an SSM profile"
    aws["iam_instance_profile"] = "the-other-profile"
    p.write_text(yaml.safe_dump(data, sort_keys=False))
    run = FixtureRun(tmp_path, monkeypatch, config_root=root)
    try:
        assert run.run(["base-image"], apply=False).ok
        sources = list((run.generated / "base-image").rglob("*.pkr.hcl"))
        text = "\n".join(s.read_text() for s in sources)
        assert 'iam_instance_profile = "AmazonSSMRoleForInstancesQuickSetup"' in text
        assert "the-other-profile" not in text, "the SSM profile wins on every source"
    finally:
        run.restore_cwd()

