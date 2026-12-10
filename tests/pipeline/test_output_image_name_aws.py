# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""Declared output image names on AWS: the fixture's AWS OS builders and
their AWS entries declare their names without the run's timestamp; those
prefixes resolve as declared (an entry's over its OS builder's) with no
finding, and ``validate`` says each build's name; and the AWS runtime's own
name rules (3 to 128 characters, case kept) beside the core's defaults.

Carried from cs-image-system-3's ``tests/test_output_image_name.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was, over this family's fixture (read at
``tests/fixture`` here, ``tests/fixtures/config`` there). The file's other
cases (the field at three levels, the default names, the refusals, the docs)
are the core's and stay there, proven on docker.

Since the kit 0.2.11 (cs-image-system-3's specification 018) the default
name answers are the image provider's, and the runtime's base forwards
them to its provider, so they can no longer be asked of the runtime's base
without a runtime. ``test_the_runtime_rules_themselves`` asks them where
the installed kit keeps them (``_image_name_defaults``), at both ends of
this family's kit range; what it asserts is unchanged.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from pathlib import Path

from family import FIXTURE_CONFIG, copy_config, load_context, stub_environment

AWS = "aws-east2-runtime"
#: the names the fixture's OS builders and their AWS entries declare
DECLARED = ['"{{ this.name }}-{{ this.family }}-{{ this.family_version }}"',
            '"AWS-{{ this.display_name }}-{{ this.parent.family }}-{{ this.parent.family_version }}"',
            '"NOSCSB-{{ this.name }}-{{ this.family }}-{{ this.family_version }}"',
            '"NOSCSB-AWS-RHEL9-{{ this.name }}"',
            '"{{ this.name }}-{{ this.family }}-{{ this.family_version }}"',
            '"NOSCSB-AWS-RH10-{{ this.parent.name }}-{{ this.name }}"']


def _names(ctx, runtime: str) -> dict[str, tuple[str, bool]]:
    from cs_image_system.base.image_names import output_names_by_runtime
    return {who: (prefix, declared) for who, prefix, declared in output_names_by_runtime(ctx)[runtime]}


def _findings(ctx) -> list[str]:
    from cs_image_system.engine.commands.validate import check_image_names
    return [str(e) for e in check_image_names(ctx)]



def test_the_fixture_declares_its_names_without_a_timestamp():
    """AWS-only (specification 007): the names it reads are the fixture's
    AWS OS builders' and their AWS entries'; the fixture's docker base
    declares none."""
    text = (FIXTURE_CONFIG / "cfg" / "os-builders.yml").read_text()
    declared = re.findall(r'^\s+output_image_name: (".*")$', text, re.M)
    assert not Counter(DECLARED) - Counter(declared), declared
    assert not any("execution" in d for d in declared)
    assert not re.search(r"^\s+# output_image_name", text, re.M), "stage 22.3's commented lines are gone"


def test_the_fixtures_prefixes_resolve_as_declared_and_have_no_finding(tmp_path: Path, monkeypatch, caplog):
    """AWS-only (specification 007): the prefixes it resolves are the
    fixture's AWS declarations; cs-image-system-3's docker case proves the rule."""
    stub_environment(monkeypatch)
    ctx = load_context(copy_config(tmp_path))
    aws = _names(ctx, AWS)
    assert aws["OS builder 'my-deb-12'"] == ("AWS-aws-my-deb-12BB-debian-12", True)     # the entry's, over the builder's
    assert aws["OS builder 'basic-rhel-9'"] == ("NOSCSB-AWS-RHEL9-aws-my-rhel9", True)
    assert aws["OS builder 'basic-rh-10'"] == ("NOSCSB-AWS-RH10-basic-rh-10-aws-my-rhel8", True)
    assert aws["image 'imgfile-basic-dask'"] == ("imgfile-basic-dask-pckr-ebs-ans", False)
    with caplog.at_level(logging.INFO, logger="cs_image_system.engine.commands.validate"):
        assert _findings(ctx) == []
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("image name:")]
    assert any("imgfile-basic-dask-pckr-ebs-ans-<timestamp>" in ln and AWS in ln and "declared" not in ln for ln in lines), lines
    assert any("NOSCSB-AWS-RH10-basic-rh-10-aws-my-rhel8-<timestamp>" in ln and "declared" in ln for ln in lines), lines


def _image_name_defaults() -> type:
    """The class whose methods are the kit's default image-name answers: the
    image provider's base from the kit 0.2.11 on, the runtime's base before
    it. Neither default reads its instance, so each is asked with None."""
    try:
        from cs_image_system.base.basic.builder_base_image_provider import ImageProviderBase
    except ImportError:
        from cs_image_system.base.basic.builder_base_runtime import RuntimeBuilderBase
        return RuntimeBuilderBase
    return ImageProviderBase


def test_the_runtime_rules_themselves():
    """AWS-only (specification 007): the AWS runtime's own image name rules;
    the last two lines are the core's defaults."""
    defaults = _image_name_defaults()
    aws = __import__("cs_image_system.aws_runtime.aws_runtime_builders", fromlist=["AwsCloudBuilder"]).AwsCloudBuilder
    aws_rule = aws.image_name_problem
    short = aws_rule(None, "ab")
    assert short and "3 to 128" in short and "'ab'" in short
    assert "3 to 128" in (aws_rule(None, "a" * 129) or "")
    assert aws_rule(None, "Fine (name) [v1] a.b/c-d'e@f_g") is None
    # AWS keeps case: its runtime's own answer if it has one, else the kit's default
    as_made = vars(aws).get("image_name_as_made", defaults.image_name_as_made)
    assert as_made(None, "NOSCSB.AWS.RH10") == "NOSCSB.AWS.RH10"
    assert defaults.image_name_problem(None, "anything at all!") is None                      # type: ignore[arg-type]
    assert defaults.image_name_as_made(None, "As Is") == "As Is"                             # type: ignore[arg-type]

