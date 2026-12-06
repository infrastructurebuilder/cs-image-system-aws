# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""A configuration names the family's words bare or qualified
(cs-image-system-3 specification 007, story 3, scenario 2). The namespaces
are derived from the distributions' names: ``aws-runtime``,
``aws-tofu-ebs-instance`` and ``aws-state`` (cs-image-system-3
specification 016 renamed the last two); the bare words are unchanged, so a
tree written with them loads as before. Written qualified
(``aws-runtime/aws``, ``aws-tofu-ebs-instance/tofu``,
``aws-tofu-ebs-instance/tf-aws-ebs``, ``aws-state/s3``), the words load to
the same classes and a whole run emits exactly what the bare words do
(cs-image-system-3 specifications 006 and 009, released in its
0.1.15.dev1). A word written with a former namespace (``tf-ebs-instance/``,
``tf-s3-state/``) is refused naming the installed forms: those cases are
``test_unknown_prefix_aws.py``'s, carried from cs-image-system-3."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from family import FixtureRun, copy_config

from cs_image_system.system import testing as kit

#: (file under cfg/, list key, builder name, its qualified type)
QUALIFIED = (
    ("runtime-builders.yml", "runtime_builders", "aws-east2-runtime", "aws-runtime/aws"),
    ("instance-builders.yml", "instance_builders", "open-tofu", "aws-tofu-ebs-instance/tofu"),
    ("storage-builders.yml", "storage_builders", "aws-ebs", "aws-tofu-ebs-instance/tf-aws-ebs"),
    ("state-backends.yml", "state_backends", "s3-east1", "aws-state/s3"),
)


def _qualify(root: Path, words=QUALIFIED) -> None:
    for name, key, builder, word in words:
        path = root / "cfg" / name
        data = yaml.safe_load(path.read_text())
        entry = next(e for e in data[key] if e["name"] == builder)
        entry["type"] = word
        path.write_text(yaml.safe_dump(data, sort_keys=False))


@pytest.mark.parametrize("qualified", [False, True], ids=["bare", "qualified"])
def test_the_family_words_load_bare_and_qualified(tmp_path: Path, monkeypatch, qualified: bool):
    root = copy_config(tmp_path)
    if qualified:
        _qualify(root)
    run = FixtureRun(tmp_path, monkeypatch, config_root=root)
    try:
        ctx = run.ctx
        assert type(ctx.runtime_builders["aws-east2-runtime"]).__module__.startswith("cs_image_system.aws_runtime")
        assert type(ctx.instance_builders["open-tofu"]).__module__.startswith(
            "cs_image_system.aws_tofu_ebs_instance_plugin")
        assert type(ctx.storage_builders["aws-ebs"]).__module__.startswith(
            "cs_image_system.aws_tofu_ebs_instance_plugin")
        assert type(ctx.state_backends["s3-east1"]).__module__.startswith("cs_image_system.aws_state_plugin")
    finally:
        run.restore_cwd()


@pytest.mark.parametrize("words", [QUALIFIED[:2], QUALIFIED], ids=["runtime-and-instance", "all-four"])
def test_a_whole_run_with_qualified_words_emits_the_bare_golden(tmp_path: Path, monkeypatch, golden_dir, words):
    """cs-image-system-3 specifications 006 (the runtime word, FR-008) and 009 (every builder word): a
    whole stubbed run of the fixture with its words written qualified emits, file for file, the golden
    the bare words pin."""
    root = copy_config(tmp_path)
    _qualify(root, words)
    run = FixtureRun(tmp_path, monkeypatch, config_root=root)
    try:
        summary = run.run("all", apply=True)
        assert summary.ok, summary.error
        kit.assert_matches(golden_dir, kit.emitted(run.generated, run.meta_state),
                           regenerate_with="(no regeneration: the qualified words must emit the bare golden)")
    finally:
        run.restore_cwd()
