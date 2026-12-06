# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS family's namespaces: the AWS instance root's plugin carries the
OpenTofu version checker, and beside a second roots plugin carrying the same
class it is one registration under two namespaces, resolved by the bare
word ``tofu`` and by each qualified form; installed, the root's own
instance-builder word ``tofu`` resolves bare and as
``aws-tofu-ebs-instance/tofu`` to one class; and the family's plugins take
their distributions' namespaces (``aws-runtime``, ``aws-tofu-ebs-instance``).

Carried from cs-image-system-3's ``tests/test_registration_namespaces.py``
as of v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only
there, every assertion as it was. There the checker case loaded the AWS
root beside the docker roots (``tf-docker``); no docker plugin is installed
here, so the second roots plugin is the stand-in the core's own case there
loads beside docker (``stand-in-roots``, carrying the same
``TofuVersionChecker``). The namespace derivation, the ambiguity rules and
the discovery refusals are the core's and stay there.
"""
from __future__ import annotations

from typing import Any, cast

from cs_image_system.base.registry import Registry
from cs_image_system.contract.constants import VCT
from cs_image_system.contract.metadata import PluginMetadata
from cs_image_system.engine import loader

WORD = "tofu"
#: the AWS instance root's plugin, by its namespace
ROOTS = {"aws-tofu-ebs-instance": "cs_image_system.aws_tofu_ebs_instance_plugin.main"}
#: a second terraform-root plugin's namespace, a stand-in carrying the same checker beside the AWS root
STAND_IN_ROOTS = "stand-in-roots"


def _plugin(namespace: str | None, cls: type) -> PluginMetadata:
    return PluginMetadata(services={WORD: [cast(Any, cls)]}, namespace=namespace)


def _load(reg: Registry, md: PluginMetadata, namespace: str) -> None:
    """What the loader does for one plugin's metadata."""
    reg.register_plugin_metadata(md, namespace=namespace)
    for services in md.services.values():
        for service in services:
            reg.register_service(service, namespace=namespace)



def _same_class_under_two_namespaces(reg: Registry, namespaces: list[str]) -> None:
    from cs_image_system.tofu_roots.tofu_instance_builder import TofuVersionChecker
    keys = [k for k in reg.registration_keys(VCT.VERSION_CHECKER) if k.name == WORD]
    assert [k.namespace for k in keys] == sorted(namespaces)
    assert reg.get_model(VCT.VERSION_CHECKER, WORD) is TofuVersionChecker
    assert reg.get_builder_for_model(WORD, VCT.VERSION_CHECKER) is TofuVersionChecker
    for namespace in namespaces:
        assert reg.get_model(VCT.VERSION_CHECKER, f"{namespace}/{WORD}") is TofuVersionChecker
    assert reg.models_under(VCT.VERSION_CHECKER)[WORD] is TofuVersionChecker
    assert reg.vct_type_registry[VCT.VERSION_CHECKER].count(TofuVersionChecker) == 1
    assert sorted(k.namespace for k in reg.reverse_registry[TofuVersionChecker]) == sorted(namespaces)



# AWS-only (specification 007): the AWS instance root's own plugin carries the same checker as docker's;
# T040 carries it. Here the second roots plugin is the stand-in (no docker roots are installed).
def test_the_aws_and_docker_roots_carry_one_checker_registration():
    from cs_image_system.tofu_roots.tofu_instance_builder import TofuVersionChecker
    reg = Registry()
    for namespace, module in ROOTS.items():
        _load(reg, __import__(module, fromlist=["initialize"]).initialize(), namespace)
    _load(reg, _plugin(None, TofuVersionChecker), STAND_IN_ROOTS)
    _same_class_under_two_namespaces(reg, [*ROOTS, STAND_IN_ROOTS])


# AWS-only (specification 007): the AWS instance root's own word, `tofu`; T040 carries it.
def test_the_installed_aws_root_answers_the_bare_word_and_its_qualified_form():
    from cs_image_system.engine.loader import installed_registry
    reg = installed_registry()
    aws_root = reg.get_model(VCT.INSTANCE_BUILDER_MODEL, WORD)
    assert aws_root is not None and reg.get_model(VCT.INSTANCE_BUILDER_MODEL, f"aws-tofu-ebs-instance/{WORD}") is aws_root


# AWS-only (specification 007): the AWS family's plugins take their distributions' namespaces; T040 carries it.
def test_the_aws_plugins_carry_the_namespaces_of_their_distributions():
    loader.discover_plugins()
    derived = {d.name: d.derived_namespace for d in loader._discovered_plugins()}
    assert derived["aws_plugin"] == "aws-runtime"
    assert derived["aws-tofu-ebs-instance-plugin"] == "aws-tofu-ebs-instance"
