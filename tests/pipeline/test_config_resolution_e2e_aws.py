# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The config-load pipeline end to end over this family's fixture, in AWS's
packer words: an os-resolved base image's source is a ``data "amazon-ami"``
block filtered on the resolved image id, feeding ``source "amazon-ebs"``; and
an execution run defers its base images (no vendor query, no base build),
a chained image looking its base up as ``owners = ["self"]`` /
``most_recent``.

Carried from cs-image-system-3's ``tests/test_config_resolution_e2e.py`` as
of v0.1.18.dev1 (specification 007, T040): the two cases marked aws-only
there, every assertion as it was. The file's other cases (the load, the
pass limit, string stages, the docker bake from the resolution and the
series tag) are the core's and stay there, proven on docker. The autouse
fixture keeps only what this tree needs (the fixture's test identity); the
docker daemon's stand-in and the Okta workspace's variables there answer
entries this fixture does not have, and the deferred case no longer
patches the docker runtime's query, since no docker runtime is installed
(the loop over every declared runtime that follows it is kept).
"""
import os
import types
from typing import Any, cast

import pytest
from family import FIXTURE_CONFIG


@pytest.fixture
def cwd_guard():
    prev = os.getcwd()
    try:
        yield
    finally:
        os.chdir(prev)


@pytest.fixture(autouse=True)
def no_cloud(monkeypatch):
    """Nothing here reaches a cloud: these tests exercise the config
    pipeline, not a provider (a load asks no cloud anything). The installed
    plugins are discovered first, as cs-image-system-3's session start did
    and the test kit's ``stub_core`` does: these cases load without it."""
    from cs_image_system.engine.loader import discover_plugins
    discover_plugins()
    monkeypatch.setenv("CSIS_CONFIG_IDENTITY", str(FIXTURE_CONFIG / ".age-identity"))   # the fixture's TEST identity


# aws-only (T040 carries it): AWS's packer words (data "amazon-ami", source
# "amazon-ebs", the image-id filter). The core rule is proven on docker in cs-image-system-3.
def test_image_to_source_emits_psi_backed_data_block(monkeypatch, cwd_guard, tmp_path):
    """image_to_source consumes ProviderSpecificImages directly.

    Runs the pipeline over the fixture's cfg/ with the cloud image query
    stubbed, then converts an os-resolved BaseImage to packer HCL and asserts
    the data "amazon-ami" block carries the PSI's resolved image-id filter.
    """
    monkeypatch.setenv("USER", "testuser")

    # Stub the cloud queries: no EC2 calls during resolution.
    from cs_image_system.aws_runtime.aws_runtime_builders import AwsCloudBuilder
    monkeypatch.setattr(AwsCloudBuilder, "query_provider_image",
                        lambda self, osb: ("ami-0feedfacecafebeef", "amazon", {}))

    # This test's premise is a base image that still NEEDS a bake (an
    # os-resolved base attached to the image builder). Since convergent bakes
    # a current series head is skipped, and the live meta-state
    # records real AWS heads for every base (the last one, basic-rh-10@aws)
    # -- work on a copy with the lineage/pins stripped,
    # like the execution-run test below. (The frozen fixture carries no
    # meta-state at all; the strip is kept as the guard.)
    import shutil
    import types
    root = tmp_path / "config"
    shutil.copytree(FIXTURE_CONFIG, root,
                    ignore=shutil.ignore_patterns("generated", ".terraform"))
    for f in ("lineage.yaml", "pins.yaml"):
        (root / "meta-state" / f).unlink(missing_ok=True)
    from cs_image_system.engine.config_loader import read_config_and_transform
    ctx = read_config_and_transform(cast(Any, types.SimpleNamespace(obj={})),
                                    root, False)
    # every other runtime the fixture declares answers a placeholder: only
    # the AWS emission is asserted here
    for rtb in ctx.runtime_builders.values():
        if not isinstance(rtb, AwsCloudBuilder):
            monkeypatch.setattr(type(rtb), "query_provider_image", lambda self, osb: ("vendor-image", "vendor", {}))

    from cs_image_system.contract.lifecycle import ExecutionLifecyclePhase
    from cs_image_system.engine.commands.resolve import predefined_resolve
    assert predefined_resolve(ctx, ExecutionLifecyclePhase.RESOLUTION, True)

    # Resolution registered a resolved PSI per os-builder x runtime.
    psis = ctx.provider_specific_images
    assert psis, "resolution should have registered provider-specific images"
    assert any(p.identifier == "ami-0feedfacecafebeef" and p.is_resolved()
               for p in psis.values())

    ib = ctx.image_builders["pckr-ebs-ans"]
    runtime = ib.model.get_runtime_provider()
    base_images = [i for i in ib.get_images(os_builder=True)
                   if i.get_image_runtime_subconfig_for_runtime(runtime)]
    assert base_images, "os-resolved base images should be attached to the image builder"
    bi = base_images[0]

    lines = cast(Any, ib).image_to_source("amazon-ebs", runtime, bi)
    hcl = "\n".join(lines)
    assert f'data "amazon-ami" "{bi.name}_{runtime}"' in hcl
    assert '"image-id" = "ami-0feedfacecafebeef"' in hcl.replace("  ", " ") or \
           "ami-0feedfacecafebeef" in hcl
    assert f'source "amazon-ebs" "{bi.name}"' in hcl
    assert f"data.amazon-ami.{bi.name}_{runtime}.id" in hcl


# aws-only (T040 carries it): AWS's deferred lookup words (owners "self",
# most_recent). The core rule is proven on docker in cs-image-system-3.
def test_execution_run_defers_base_images_no_query_no_build(monkeypatch, cwd_guard, tmp_path):
    """Execution runs never build base images.

    Two-run spec: the base run (--base-only) builds base images; the execution
    run consumes its RESULTS. So resolution here must make no vendor-image
    cloud query, must not hand base images to the image builder (packer never
    builds them), and must register a DEFERRED PSI per base image whose name
    pattern locates the base run's built artifact -- which chained images then
    consume as an owners=self / most_recent data lookup.
    """
    monkeypatch.setenv("USER", "testuser")

    from cs_image_system.aws_runtime.aws_runtime_builders import AwsCloudBuilder

    def _no_query(self, osb):
        raise AssertionError(
            "execution runs must not query the provider for base images")
    monkeypatch.setattr(AwsCloudBuilder, "query_provider_image", _no_query)

    # This test's premise is a FRESH system (no pins): since the first live
    # bake, the live tree's committed meta-state recorded real
    # builds, and a chained image would correctly pin to the series head
    # (N17) instead of emitting the deferred name-pattern lookup. Work on a
    # copy with the lineage/pins stripped (the frozen fixture carries none;
    # the strip is kept as the guard).
    import shutil
    root = tmp_path / "config"
    shutil.copytree(FIXTURE_CONFIG, root,
                    ignore=shutil.ignore_patterns("generated", ".terraform"))
    for f in ("lineage.yaml", "pins.yaml"):
        (root / "meta-state" / f).unlink(missing_ok=True)

    from cs_image_system.engine.config_loader import read_config_and_transform
    ctx = read_config_and_transform(cast(Any, types.SimpleNamespace(obj={})),
                                    root, False)
    for rtb in ctx.runtime_builders.values():                 # whichever runtimes the fixture declares
        monkeypatch.setattr(type(rtb), "query_provider_image", _no_query)

    from cs_image_system.contract.lifecycle import ExecutionLifecyclePhase
    from cs_image_system.engine.commands.resolve import predefined_resolve
    assert predefined_resolve(ctx, ExecutionLifecyclePhase.RESOLUTION, False)

    from cs_image_system.contract.image import PSISourceKind
    base_psis = [p for p in ctx.provider_specific_images.values()
                 if p.source_kind == PSISourceKind.OS_BUILDER]
    assert base_psis, "each os builder x runtime should register a base-image PSI"
    assert all(not p.is_resolved() and p.deferred_name_pattern for p in base_psis)
    # User-image deferred PSIs are still created alongside.
    assert any(p.source_kind == PSISourceKind.IMAGE and not p.is_resolved()
               for p in ctx.provider_specific_images.values())

    for name, ib in ctx.image_builders.items():
        assert ib.get_images(os_builder=True) == [], (
            f"execution run handed base images to image builder {name}")

    # A chained image (source_image = a base image) emits the deferred lookup
    # against the base run's artifact, not a vendor image-id.
    ib = ctx.image_builders["pckr-ebs-ans"]
    runtime = ib.model.get_runtime_provider()
    chained = [i for i in ib.get_images(os_builder=False)
               if i.source_image and i.source_image in ctx.os_builders
               and i.get_image_runtime_subconfig_for_runtime(runtime)]
    assert chained, "fixture should include an image chained from a base image"
    img = chained[0]
    hcl = "\n".join(cast(Any, ib).image_to_source("amazon-ebs", runtime, img))
    base_psi = ctx.get_provider_specific_image(cast(str, img.source_image), runtime)
    assert base_psi is not None and base_psi.deferred_name_pattern is not None
    assert base_psi.deferred_name_pattern in hcl
    assert '"self"' in hcl and "most_recent" in hcl
    assert "image-id" not in hcl
