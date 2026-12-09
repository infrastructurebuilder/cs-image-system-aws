# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS family's standard starter, ``standard-aws-posix``, as a team
receives it: it loads and validates, it is minimal (one group, storage, OS
builder, image and instance), and it declares runtimes of its cloud alone
(``aws``).

Carried from cs-image-system-3's ``tests/test_docs_examples.py`` as of
v0.1.18.dev1 (specification 007, T040): there ``STANDARD_CLOUD`` marks
``standard-aws-posix``'s cloud AWS-only, checked there only while the family
is installed and the starter renders. These are the ``standard-aws-posix``
parametrizations of ``test_every_example_loads_and_validates``,
``test_the_standard_trees_are_minimal`` and
``test_the_standard_trees_use_their_cloud_alone``, every assertion as it
was for that starter. ``standard-aws`` also declares the Okta identity
plugin's words, which no environment here installs, so it is not loaded
here. The file's other cases (the starters' shape, workflows, guides and
markers, the docker starter) are the core's and stay there; the AWS
starters' branches of the workflow cases run in cs-image-system-3's
``tests/cloud_starters/test_starter_workflows.py``, with the families
installed.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from family import copy_example, declared_runtimes, load_context, stub_environment, stub_networks_from
from starter_support import RENDERED

#: the AWS family's standard starter, and its cloud
STANDARD = ["standard-aws-posix"]
STANDARD_CLOUD = {"standard-aws-posix": "aws"}


def _loaded(name: str, tmp_path: Path, monkeypatch):
    """(name, root, context): the starter NAME copied, stubbed and loaded."""
    stub_environment(monkeypatch)
    root = copy_example(tmp_path, name)
    stub_networks_from(monkeypatch, root)
    ctx = load_context(root, dry_run=True)
    return name, root, ctx


@pytest.fixture(params=STANDARD)
def standard_tree(request, tmp_path, monkeypatch):
    return _loaded(request.param, tmp_path, monkeypatch)


def _validation_errors(ctx) -> list[str]:
    from cs_image_system.engine.commands.run_lifecycles import validate_only
    return validate_only(ctx)


def test_every_example_loads_and_validates(standard_tree):
    name, root, ctx = standard_tree
    assert _validation_errors(ctx) == [], name


def test_the_standard_trees_are_minimal(standard_tree):
    name, root, ctx = standard_tree
    assert len(ctx.groups) == 1, [g.get_name() for g in ctx.groups]
    assert len(ctx.storages) == 1, [s.get_name() for s in ctx.storages]
    assert len(ctx.os_builders) == 1, sorted(ctx.os_builders)
    assert len(ctx.images) == 1, [i.get_name() for i in ctx.images]
    assert len(ctx.instances) == 1, [i.get_name() for i in ctx.instances]


def test_the_standard_trees_use_their_cloud_alone():
    from cs_image_system.system.starters import STARTERS
    assert set(STANDARD_CLOUD) <= set(STARTERS), sorted(set(STANDARD_CLOUD) - set(STARTERS))
    for name in STANDARD:
        types = {r.get("type") for r in declared_runtimes(RENDERED() / name)}
        assert len(types) == 1, f"{name} declares runtimes of types {types}"
        if name in STANDARD_CLOUD:
            assert types == {STANDARD_CLOUD[name]}, f"{name} declares runtimes of types {types}"
