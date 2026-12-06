# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS runtime documents its own translation: its README carries an
"Image query translation" table, one row per key of the system's
vocabulary, saying exactly what ``supported_query_keys()`` says, and names
the part of the image-source catalog the plugin ships
(``data/image-sources.yml``).

Carried from cs-image-system-3's ``tests/test_docs_image_sources.py`` as of
v0.1.18.dev1 (specification 007, T040): the ``aws-runtime-plugin``
parametrization of its two README cases, marked AWS-only there, every
assertion as it was. The docker plugin's README and the contract's
vocabulary list stay there.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, cast

import pytest
from family import REPO

from cs_image_system.contract.image import QUERY_KEYS

HEADING = "### Image query translation"
ROW = re.compile(r"^\|\s*`([a-z_]+)`\s*\|\s*([^|]*?)\s*\|")


def _runtimes():
    from cs_image_system.aws_runtime.aws_runtime_builders import AwsCloudBuilder
    return [("aws-runtime-plugin", AwsCloudBuilder)]



def _table(readme: Path) -> dict[str, str]:
    text = readme.read_text()
    assert HEADING in text, f"{readme.relative_to(REPO)} has no '{HEADING}' section"
    section = text.split(HEADING, 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]
    rows: dict[str, str] = {}
    for line in section.splitlines():
        m = ROW.match(line)
        if m and m.group(1) != "key":
            rows[m.group(1)] = m.group(2)
    return rows


@pytest.mark.parametrize("package, builder", _runtimes(), ids=[p for p, _ in _runtimes()])
def test_the_translation_table_says_what_the_plugin_declares(package: str, builder: type):
    rows = _table(REPO / "packages" / package / "README.md")
    missing = [k for k in QUERY_KEYS if k not in rows]
    assert not missing, f"{package}: the table lacks a row for {missing}"
    documented = {k for k, native in rows.items() if native.lower() != "refused"}
    declared = builder.supported_query_keys(cast(Any, None))      # the hook reads nothing of self
    assert documented == declared, (f"{package}: the README says {sorted(documented)} are translated, "
                                    f"the plugin says {sorted(declared)}")


@pytest.mark.parametrize("package, builder", _runtimes(), ids=[p for p, _ in _runtimes()])
def test_the_readme_names_the_catalog_part_the_plugin_ships(package: str, builder: type):
    text = (REPO / "packages" / package / "README.md").read_text()
    data = next(d for d in (REPO / "packages" / package / "src" / "cs_image_system").iterdir()
                if (d / "data" / "image-sources.yml").is_file()) / "data" / "image-sources.yml"
    assert "data/image-sources.yml" in text, f"{package}: the README does not name {data.relative_to(REPO)}"
    assert builder.image_source_entries(), f"{package}: the plugin ships no catalog entries"

