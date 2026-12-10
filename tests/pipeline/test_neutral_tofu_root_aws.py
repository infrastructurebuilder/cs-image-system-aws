# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS instance root on the provider-neutral Terraform root: it imports
no other provider's runtime or root, builds its builders and models on the
four neutral bases of ``tofu-roots``, and its plugin registers the
OpenTofu version checker.

Carried from cs-image-system-3's ``tests/test_neutral_tofu_root.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was but the forbidden names (below). The file's
other cases (the docker root's import graph, bases, dependencies and
registration; the neutral bases' own imports) are the core's and stay
there.

The forbidden names follow the core: since cs-image-system-3's
specification 018 (0.1.22.dev1) the docker plugin is one package of four
parts under ``cs_image_system.docker`` (its runtime, images, instances and
storage), and the names it had before, ``cs_image_system.docker_runtime``
and ``cs_image_system.tf_docker_plugin``, no longer exist.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

from family import REPO

PACKAGES = REPO / "packages"

OTHER_PROVIDERS = {"cs_image_system.docker"}


def _imports(path: Path) -> set[str]:
    out: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
        elif isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
    return out


def _sources(package: str) -> list[Path]:
    return sorted((PACKAGES / package / "src").rglob("*.py"))


def _crossing(package: str, forbidden: set[str]) -> list[str]:
    hits: list[str] = []
    for f in _sources(package):
        for mod in _imports(f):
            if any(mod == x or mod.startswith(x + ".") for x in forbidden):
                hits.append(f"{f.relative_to(REPO)}: {mod}")
    return hits




def test_the_aws_root_imports_no_other_providers_runtime_or_root():
    """AWS-only (specification 007, T040): the AWS root's own import graph."""
    assert _crossing("aws-tofu-ebs-instance-plugin", OTHER_PROVIDERS) == []


NEUTRAL_BASES = ("TofuInstanceBuilderBase", "TofuStorageBuilderBase",
                 "TofuInstanceBuilderModelBase", "TofuStorageBuilderModelBase")


def _root_text(package: str) -> str:
    sources = _sources(package)
    assert sources, f"no sources under packages/{package}/src"
    return "\n".join(f.read_text() for f in sources)




def test_the_aws_root_subclasses_the_neutral_bases():
    """AWS-only (specification 007, T040): the AWS root on the same four
    bases, its instance builder among them."""
    text = _root_text("aws-tofu-ebs-instance-plugin")
    for base in NEUTRAL_BASES:
        assert re.search(rf"\(\s*{base}\b", text), base
    assert "class TofuInstanceBuilder(TofuInstanceBuilderBase[" in text



def _registers_the_tofu_version_checker(module: str) -> None:
    from cs_image_system.tofu_roots.tofu_instance_builder import TofuVersionChecker
    md = __import__(module, fromlist=["initialize"]).initialize()
    assert any(TofuVersionChecker in classes for classes in md.services.values()), module



def test_the_aws_root_plugin_registers_the_tofu_version_checker():
    """AWS-only (specification 007, T040): the AWS root's registration."""
    _registers_the_tofu_version_checker("cs_image_system.aws_tofu_ebs_instance_plugin.main")
