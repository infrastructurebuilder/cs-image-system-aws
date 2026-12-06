# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS family's Terraform modules ship inside its runtime plugin: they
are listed under its namespace (``aws-runtime``), its entry point resolves
to a directory, a written copy is stamped with its plugin, and ``modules``
lists ``aws_instance`` first with its namespace.

Carried from cs-image-system-3's ``tests/test_module_sources.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was. The file's other cases (the declaration, the
stamps, refreshes and refusals, overrides, the command's writes) are the
core's and stay there, proven on the docker family's and the engine's
modules.
"""
from __future__ import annotations

from importlib.metadata import entry_points
from pathlib import Path

from typer.testing import CliRunner

from cs_image_system.contract.modules import MODULES_ENTRY_POINT_GROUP
from cs_image_system.engine import modules as m
from cs_image_system.system.cli import app

#: the AWS family's own modules
AWS_EXPECTED = {
    "aws-runtime": {"aws_instance", "aws_storage_ebs", "aws_storage_efs", "aws_storage_s3", "bootstrap_aws"},
}
AWS_PACKAGE = "cs_image_system.aws_runtime"


def _by_namespace() -> dict[str, set[str]]:
    installed = m.installed_modules()
    by_namespace: dict[str, set[str]] = {}
    for name, source in installed.items():
        by_namespace.setdefault(source.namespace, set()).add(name)
        assert source.name == name and source.path.is_dir() and any(source.path.glob("*.tf")), name
        assert source.version and source.distribution.startswith("cs-image-system")
    assert list(installed) == sorted(installed), "deterministic, sorted by name"
    return by_namespace



# AWS-only (specification 007): the AWS family's own modules, under its namespace; T040 carries it.
def test_the_aws_family_ships_its_modules_under_its_namespace():
    by_namespace = _by_namespace()
    assert {ns: names for ns, names in by_namespace.items() if ns in AWS_EXPECTED} == AWS_EXPECTED


def _resolves(ep) -> None:
    package, sep, dirname = ep.value.partition(":")
    assert sep and dirname == "tfmodules", ep.value
    from importlib.resources import files
    assert Path(str(files(package) / dirname)).is_dir(), ep.value




# AWS-only (specification 007): the AWS family's own entry point; T040 carries it.
def test_the_aws_entry_point_value_resolves_to_an_existing_directory():
    eps = [e for e in entry_points(group=MODULES_ENTRY_POINT_GROUP) if e.value.startswith(AWS_PACKAGE)]
    assert len(eps) == len(AWS_EXPECTED), [e.value for e in eps]
    for ep in eps:
        _resolves(ep)



# AWS-only (specification 007): the AWS family's module stamped with its namespace; T040 carries it.
def test_materialise_stamps_the_aws_module_with_its_plugin(tmp_path: Path):
    dest = tmp_path / "tfmodules"
    report = m.materialise_modules(dest)
    assert (dest / "aws_instance" / m.STAMP_FILE).read_text().splitlines()[0] == "plugin: aws-runtime"
    assert "modules: aws_instance: written from the release" in report.lines()


# AWS-only (specification 007): the command lists the AWS family's module first, with its namespace; T040
# carries it.
def test_the_command_lists_the_aws_module_with_its_namespace():
    listed = CliRunner().invoke(app, ["modules"])
    assert listed.exit_code == 0, listed.output
    assert listed.output.strip().splitlines()[0].startswith("aws_instance  aws-runtime ")

