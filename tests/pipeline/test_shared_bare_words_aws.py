# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""One class several plugins register is not ambiguous: the AWS instance
root's plugin registers the OpenTofu version checker under its namespace
(``aws-tofu-ebs-instance``), and beside a second roots plugin carrying the
same class ``preflight`` says no shared-bare-words line.

Carried from cs-image-system-3's ``tests/test_shared_bare_words.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion it can make here. There the second roots plugin was the
installed docker roots (``tf-docker``); no docker plugin is installed here,
so a stand-in roots plugin carries the same class beside the installed AWS
root, as the core's own case there does beside docker, and the namespace
assertion names ``stand-in-roots`` where it named ``tf-docker``. The
warning's other cases (two stand-in plugins sharing bare words, the
preflight line, the refusal) are the core's and stay there.
"""
from __future__ import annotations

from typing import Any, cast

from cs_image_system.contract.constants import VCT
from cs_image_system.contract.metadata import PluginMetadata
from cs_image_system.engine import loader
from cs_image_system.engine.commands import preflight


# AWS-only (specification 007): the AWS instance root's plugin and docker's both register the tofu checker;
# T040 carries it, with the stand-in roots in docker's place.
def test_the_aws_and_docker_roots_share_the_tofu_checker_with_no_line():
    from cs_image_system.tofu_roots.tofu_instance_builder import TofuVersionChecker
    reg = loader.installed_registry()
    md = PluginMetadata(services={"tofu": [cast(Any, TofuVersionChecker)]})
    reg.register_plugin_metadata(md, namespace="stand-in-roots")
    reg.register_service(cast(Any, TofuVersionChecker), namespace="stand-in-roots")
    tofu = [k for k in reg.registration_keys(VCT.VERSION_CHECKER) if k.name == "tofu"]
    assert {"aws-tofu-ebs-instance", "stand-in-roots"} <= {k.namespace for k in tofu}, tofu
    assert preflight.shared_bare_words(reg) == []
