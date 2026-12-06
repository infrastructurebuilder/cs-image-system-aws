# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS state plugin's s3 backends are pulled into the run's Terraform
collector beside the core's ``local`` ones, and that plugin imports
nothing of hashicorp-utils for it.

Carried from cs-image-system-3's ``tests/test_contract.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion as it was. The shared fixture there declared the core's
``local-dev`` backend beside the s3 ones; this family's fixture declares
s3 alone, so the case's copy declares ``local-dev`` (as the shared fixture's
``cfg/state-backends-3.yml`` did) before it loads, for the collector to pull
both kinds. The file's other cases (the contract's surface, conformance,
the core's backends, the import closure) are the core's and stay there.
"""
from __future__ import annotations

from family import FIXTURE_CONFIG, REPO, load_context

#: the core's `local` backend, as cs-image-system-3's shared fixture declared it (cfg/state-backends-3.yml)
LOCAL_DEV = "state_backends:\n  - name: local-dev\n    type: local\n    path: state\n"


# AWS-only (specification 007): the AWS state plugin's s3 backends are pulled beside the core's `local`
# ones, and that plugin imports nothing of hashicorp-utils for it; T040 carries it.
def test_the_collector_pulls_the_s3_backends_beside_the_local_ones(tmp_path, monkeypatch):
    from family import copy_config, stub_environment

    from cs_image_system.hashicorp_utils.collector import terraform_collector
    monkeypatch.setenv("CSIS_CONFIG_IDENTITY", str(FIXTURE_CONFIG / ".age-identity"))
    stub_environment(monkeypatch)
    root = copy_config(tmp_path)
    (root / "cfg" / "state-backends-3.yml").write_text(LOCAL_DEV)
    col = terraform_collector(load_context(root))
    declared = {b.type for b in col._backends.values()}
    assert {"s3", "local"} <= declared, declared
    for source in (REPO / "packages" / "aws-state-plugin" / "src").rglob("*.py"):
        assert "hashicorp_utils" not in source.read_text(), source.relative_to(REPO)
