# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS runtime's part of the image-source catalog and its words for the
system's query vocabulary: the part it ships is exactly the AWS rows the
one-file catalog held, and only its own blocks; the fixture's layer lands on
it, with a version on the generic block; the effective query of an AWS entry
is the part under the declarations; the runtime translates the query into
EC2's words; and ``validate`` prints every resolved AWS query in both
vocabularies.

Carried from cs-image-system-3's ``tests/test_image_sources.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there and
the ``aws`` parametrization of ``test_each_runtime_ships_only_its_own_blocks``,
over this family's fixture. The file's other cases (the vocabulary, the
layers, the families, validate's refusals, qualified runtime words) are the
core's and stay there, proven on docker and the cloud double. Where a case
there also read the docker runtime's part (installed beside AWS there, never
here), that part is said below at the case.
"""
from __future__ import annotations

import logging
import re

import pytest
import yaml
from family import FIXTURE_CONFIG, copy_config, load_context, stub_environment

from cs_image_system.contract.image import QUERY_KEYS, ImageQuery

AWS_RUNTIME = "aws-east2-runtime"
ALMA_AWS_ACCOUNT = "764336703387"


def _block(cat, family: str, version: str, runtime_type: str) -> ImageQuery:
    block = cat.block(family, version, runtime_type)
    assert block is not None, (family, version, runtime_type)
    return block


def _entry(ctx, osb_name: str, image_builder: str):
    osb = ctx.os_builders[osb_name]
    return next(e for e in osb.get_configs_for_image_builders().values() if e.get_image_builder() == image_builder)


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    stub_environment(monkeypatch)
    c = load_context(copy_config(tmp_path))
    yield c


#: every (family, versions, runtime type, query) the release catalog carried
#: for this repository's runtimes (aws, docker) when it was one file in the
#: base package: the split by runtime must lose none of them and invent none
CATALOG_BEFORE_THE_SPLIT: list[tuple[str, tuple[str, ...], str, dict]] = [
    ('rhel', (), 'aws', {'publisher': ['309956199498'], 'name': 'RHEL-{version}*x86_64*', 'root_device': 'ebs', 'virtualization': 'hvm'}),
    ('rhel', (), 'docker', {'publisher': ['library'], 'name': 'rockylinux', 'version': '{version}'}),
    ('rhel', ('10',), 'docker', {'publisher': ['library'], 'name': 'almalinux', 'version': '{version}'}),
    ('alma-linux', (), 'aws', {'publisher': ['764336703387'], 'name': 'AlmaLinux OS {version}*x86_64*', 'root_device': 'ebs', 'virtualization': 'hvm'}),
    ('alma-linux', (), 'docker', {'publisher': ['library'], 'name': 'almalinux', 'version': '{version}'}),
    ('rocky-linux', (), 'aws', {'publisher': ['792107900819'], 'name': 'Rocky-{version}-EC2-Base*x86_64*', 'root_device': 'ebs', 'virtualization': 'hvm'}),
    ('rocky-linux', (), 'docker', {'publisher': ['library'], 'name': 'rockylinux', 'version': '{version}'}),
    ('centos-stream', (), 'docker', {'publisher': ['quay.io/centos'], 'name': 'centos', 'version': 'stream{version}'}),
    ('fedora', (), 'aws', {'publisher': ['125523088429'], 'name': 'Fedora-Cloud-Base*{version}*x86_64*', 'root_device': 'ebs', 'virtualization': 'hvm'}),
    ('fedora', (), 'docker', {'publisher': ['library'], 'name': 'fedora', 'version': '{version}'}),
    ('debian', (), 'aws', {'publisher': ['136693071363'], 'name': 'debian-{version}-amd64-*', 'root_device': 'ebs'}),
    ('debian', (), 'docker', {'publisher': ['library'], 'name': 'debian', 'version': '{version}'}),
    ('ubuntu', (), 'aws', {'publisher': ['099720109477'], 'name': 'ubuntu/images/hvm-ssd*/ubuntu-*-{version}*-amd64-server-*', 'root_device': 'ebs'}),
    ('ubuntu', (), 'docker', {'publisher': ['library'], 'name': 'ubuntu', 'version': '{version}'}),
]
#: what each family said it IS before the split
IS_BEFORE_THE_SPLIT = {"alma-linux": "rhel", "rocky-linux": "rhel", "centos-stream": "rhel"}


def test_the_split_catalog_with_the_aws_part_merges_back_to_exactly_what_the_one_file_held():
    """AWS-only (specification 007): the AWS runtime's part, against the
    one file's every AWS row. In cs-image-system-3 the docker runtime's part
    was merged beside it against all 14 rows; no docker runtime is installed
    here, so the AWS part answers for its own 6 rows (the docker part's 8
    are proven there, ``test_the_split_catalog_merges_back_to_exactly_what_the_one_file_held``)."""
    from cs_image_system.base.image_sources import packaged_default_entries
    from cs_image_system.engine.loader import installed_registry
    ours = {word: cls for word, cls in installed_registry().runtime_builder_classes().items() if word == "aws"}
    rows = [row for row in CATALOG_BEFORE_THE_SPLIT if row[2] == "aws"]
    entries = packaged_default_entries(ours)
    merged = {(e.family, tuple(e.versions), rt) for e in entries for rt in e.sources}
    assert len(CATALOG_BEFORE_THE_SPLIT) == 14
    assert len(rows) == 6
    assert merged == {(f, v, rt) for f, v, rt, _ in rows}
    assert sum(len(e.sources) for e in entries) == 6                        # no block counted twice
    for f, v, rt, q in rows:
        entry = next(e for e in entries if e.family == f and tuple(e.versions) == v)
        assert entry.sources[rt] == q, (f, v, rt)
        assert entry.is_ == IS_BEFORE_THE_SPLIT.get(f), f
        assert entry.description, (f, v)                     # every family keeps a description


@pytest.mark.parametrize("package, runtime_type", [
    ("cs_image_system.aws_runtime.aws_runtime_builders", "aws"),        # the docker parametrization stays there
])
def test_each_runtime_ships_only_its_own_blocks(package: str, runtime_type: str):
    import importlib

    from cs_image_system.base.image_sources import structure_entries
    module = importlib.import_module(package)
    cls = next(c for c in vars(module).values()
               if isinstance(c, type) and getattr(c, "csis_name", None) and c.__module__ == package
               and "Builder" in c.__name__ and not c.__name__.endswith(("Checker", "Model"))
               and c.csis_name() == runtime_type)
    raw = cls.image_source_entries()
    assert raw, f"{runtime_type} ships no catalog entries"
    entries = structure_entries(list(raw), where=runtime_type)
    assert all(e.runtime_types() == [runtime_type] for e in entries), [(e.family, e.runtime_types()) for e in entries]
    assert {f for f, _, rt, _ in CATALOG_BEFORE_THE_SPLIT if rt == runtime_type} == {e.family for e in entries}



def test_the_tree_layer_lands_on_the_aws_part_and_a_version_on_the_generic(ctx):
    """AWS-only (specification 007): the fixture's layer over the AWS
    runtime's part, and the AWS part's generic rhel block. The two lines
    there reading the docker part's rhel blocks (``rockylinux:9``,
    ``almalinux:10``) stay there: no docker runtime is installed here, and
    the docker case beside it proves them."""
    cat = ctx.image_sources   # the run's: the tree's layer over the release's
    debian = cat.block("debian", "12", "aws")
    assert debian is not None and debian.publisher == ("self", "amazon", "136693071363")   # the fixture's layer
    assert debian.name == "debian-12-amd64-*" and debian.root_device == "ebs"
    assert _block(cat, "rhel", "10", "aws").name == "RHEL-10*x86_64*"                      # the generic still answers



def test_the_effective_query_is_the_aws_part_under_the_declarations(ctx):
    """AWS-only (specification 007): the AWS runtime's part under the
    fixture's AWS entries."""
    aws = _entry(ctx, "basic-rh-10", "pckr-ebs-ans")
    assert aws.runtime_type() == "aws"
    assert aws.image_query().to_mapping() == {"name": "AlmaLinux OS 10*x86_64*", "publisher": [ALMA_AWS_ACCOUNT],
                                              "virtualization": "hvm", "root_device": "ebs"}
    # a declared query lands on the catalog's block; declared owners replace its publisher
    rhel9 = _entry(ctx, "basic-rhel-9", "pckr-ebs-ans")
    assert rhel9.image_query().to_mapping() == {"name": "RHEL-9.5*x86_64*", "publisher": ["self", "amazon"],
                                                "virtualization": "hvm", "root_device": "ebs"}
    assert dict(rhel9.query) == {"filters": {"name": "RHEL-9.5*x86_64*", "root_device_type": "ebs"}}   # as declared
    assert rhel9.get_query() == rhel9.image_query().to_mapping()


def test_the_aws_runtime_translates_the_query_into_its_own_words(ctx):
    """AWS-only (specification 007): the AWS runtime's own words."""
    aws = ctx.runtime_builders[AWS_RUNTIME]
    native = aws.translate_image_query(_entry(ctx, "basic-rh-10", "pckr-ebs-ans").image_query())
    assert native == {"owners": [ALMA_AWS_ACCOUNT],
                      "filters": {"name": "AlmaLinux OS 10*x86_64*", "root-device-type": "ebs",
                                  "virtualization-type": "hvm", "state": "available"},
                      "most_recent": True}
    assert "root_device" in aws.supported_query_keys()
    assert "family" not in aws.supported_query_keys()
    assert set(QUERY_KEYS) > aws.supported_query_keys()



def test_validate_prints_every_resolved_aws_query_in_both_vocabularies(ctx, caplog):
    """AWS-only (specification 007): the AWS runtime's words in the line."""
    from cs_image_system.engine.commands.validate import check_image_sources
    with caplog.at_level(logging.INFO, logger="cs_image_system.engine.commands.validate"):
        assert check_image_sources(ctx) == []
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("image source:")]
    assert any(ln.startswith("image source:") and "'basic-rh-10'" in ln and AWS_RUNTIME in ln and "name=AlmaLinux OS 10*x86_64*" in ln
               and "'root-device-type': 'ebs'" in ln for ln in lines), lines
    declared = {rt["name"] for rt in yaml.safe_load((FIXTURE_CONFIG / "cfg" / "runtime-builders.yml").read_text())["runtime_builders"]}
    named = {ln.split(" on runtime ")[1].split(" ")[0] for ln in lines}
    # one line per (OS builder, runtime): this fixture's three AWS OS builders (the shared fixture's
    # docker base made the fourth there)
    assert len(lines) >= 3 and named <= declared and AWS_RUNTIME in named, lines

