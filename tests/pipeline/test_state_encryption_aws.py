# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""Every S3 state backend the fixture declares encrypts its state
objects server-side, and the emission says so in every partial backend
configuration (``encrypt = true``). The flag was accepted ``false`` for
a day and then flipped; a root initialised before the flip
re-initialises with ``-reconfigure`` (the real-run init carries it).

Carried from cs-image-system-3's ``tests/test_state_encryption.py`` as of
v0.1.18.dev1 (specification 007, T040): both cases marked AWS-only there,
over this family's fixture and golden. The emission case there counted the
shared golden's six partial configurations, two of them the docker roots'
``local`` ones; this family's golden has the four roots' ``s3`` ones alone,
so its counts are ``>= 4`` files, ``>= 4`` of type ``s3`` and no floor on
``local`` (the ``local`` branch is kept: a ``local`` file still carries
``path`` alone). The core's half (a ``local`` backend's file carries
``path`` alone) stays there, on the docker roots' ``local-dev``.
"""
from __future__ import annotations

import re

import yaml
from family import FIXTURE_CONFIG, REPO

GOLDEN = REPO / "tests" / "golden" / "generated"


def test_every_declared_s3_backend_encrypts():
    declared = 0
    for path in sorted((FIXTURE_CONFIG / "cfg").glob("state-backends*.yml")):
        for backend in yaml.safe_load(path.read_text())["state_backends"]:
            if backend.get("type") == "s3":
                declared += 1
                assert backend.get("encrypt") is True, f"{path.name}: {backend['name']} does not encrypt"
    assert declared >= 2


def test_every_emitted_backend_configuration_encrypts():
    """Every S3 backend configuration encrypts its state objects. A
    `local` backend is a file on disk with no such setting: its
    file carries `path` alone, and the rule does not apply to it."""
    files = sorted(GOLDEN.rglob("*.tfbackend.hcl"))
    # the shared golden's six (four s3, two local) there; this golden's four s3 here
    assert len(files) >= 4, "the golden carries a partial backend configuration per terraform root"
    types: dict[str, int] = {}
    for path in files:
        text = path.read_text()
        header = re.match(r"# Backend '[^']+' \((?P<type>[^)]+)\)", text)
        assert header, path.relative_to(GOLDEN)
        kind = header.group("type")
        types[kind] = types.get(kind, 0) + 1
        if kind == "local":
            assert re.search(r"^path\s*=", text, flags=re.M) and "encrypt" not in text, path.relative_to(GOLDEN)
        else:
            assert re.search(r"^encrypt\s*=\s*true$", text, flags=re.M), path.relative_to(GOLDEN)
    assert types.get("s3", 0) >= 4, types
