# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

# The AWS provider family's lifecycle: init, build, test, full-test,
# release. Everything of the system it needs comes from the package index by
# range (pyproject.toml); nothing here reads another repository's checkout.

set shell := ["bash", "-uc"]

packages := "aws-runtime-plugin aws-tofu-ebs-instance-plugin aws-state-plugin"

default:
	@just --list

# One-time setup, idempotent: the environment exactly as the lock has it, from the index. CI runs
# it on the commit that moved a floor or the lock, pushed at once, so it first waits for every
# version the lock takes from TestPyPI to install (what it installs; the lock meets the floors);
# locally they are long published and the wait costs its second ask, one interval (30 seconds)
init: _wait-for-lock
	uv sync --locked --all-extras

# The three wheels and their sdists, in dist/
build:
	uv build --all-packages

# The lock, after a floor moved in the root manifest: a floor names a system release published
# minutes before, which TestPyPI lists before it can install it, so the floors are waited for first
lock: _wait-for-floors
	uv lock

# The lock moved to the newest releases the ranges allow (then `just init` installs them): the root
# manifest's ranges as written waited for first, asked alone, so the newest release each allows is
# waited for when TestPyPI lists it before it serves it (the floors are not: an upgrade installs
# none); then, after the upgrade, every version the new lock takes from TestPyPI (at that bound the
# line names uv.lock as already written). A release TestPyPI has not listed at all is not waited for
lock-upgrade: _wait-for-ranges && (_wait-for-lock "uv.lock")
	uv lock --upgrade

# Wait (10 minutes at most) until the root manifest's floors on the system install from TestPyPI,
# asked afresh, twice in a row (scripts/installable)
_wait-for-floors:
	#!/usr/bin/env bash
	set -euo pipefail
	floors=$(uv run --no-sync python scripts/installable --floors)
	uv run --no-sync python scripts/installable --wait 10 $floors

# Wait (10 minutes at most) until the newest release each of the root manifest's ranges on the
# system allows installs, each asked alone (`--no-deps`), afresh, twice in a row (scripts/installable)
_wait-for-ranges:
	#!/usr/bin/env bash
	set -euo pipefail
	ranges=$(uv run --no-sync python scripts/installable --ranges)
	uv run --no-sync python scripts/installable --wait 10 --no-deps $ranges

# Wait (10 minutes at most) until every version uv.lock takes from TestPyPI installs, each asked
# alone (`--no-deps`), afresh, twice in a row (scripts/installable); WROTE names a file the caller
# has already rewritten, which the line at the bound then names as written
_wait-for-lock wrote="":
	#!/usr/bin/env bash
	set -euo pipefail
	locked=$(uv run --no-sync python scripts/installable --locked)
	uv run --no-sync python scripts/installable --wait 10 {{ if wrote != "" { "--wrote " + wrote } else { "" } }} --no-deps $locked

# After the release's tag is pushed: wait (60 minutes at most) until the three packages at VERSION
# install from TestPyPI, twice in a row; then the release is published and installable, and the
# system's next lock or take of them can follow at once
published version:
	#!/usr/bin/env bash
	set -uo pipefail
	wanted=(); for p in {{packages}}; do wanted+=("cs-image-system-$p=={{version}}"); done
	rc=0; uv run --no-sync python scripts/installable --wait 60 "${wanted[@]}" || rc=$?
	if [ "$rc" -eq 0 ]; then echo "published: {{version}} is published and installable: ${wanted[*]}"; exit 0; fi
	echo "published: v{{version}} is tagged and pushed, not yet installable (the line above names the package)"
	exit "$rc"

# The local acceptance tests: lint, the type check (zero errors), each package's
# surface self-check, and every unit and pipeline test with the golden, under the
# test kit's strict session (a run that collects nothing or skips anything fails)
test: lint typecheck surface-check pytest

# `test`, then the legs that need more than the process: the low end of the SDK
# ranges (scripts/full-test-legs says each leg). The starters that declare AWS are
# the system's own data, rendered, validated and dry-run in cs-image-system-3 with
# this family layered in from the index
full-test: test
	uv run --no-sync python scripts/full-test-legs

# Cut a release of the family: PART is a bump-my-version part (major, minor,
# patch) or an explicit version; INDEX is `test` (TestPyPI; `pypi` is refused until 1.0), the index an
# upload token in the environment uploads to (none needed: see below). It refuses a
# version either index ever held, moves the one number in the three manifests, moves the
# lock to the newest releases the ranges allow (`lock-upgrade`, then `init`), runs
# `full-test`, builds, then commits and tags v<version>. Pushing the tag publishes the
# three (the Publish workflow, by trusted publishing: docs/RELEASING.md). `yes` as the
# third argument is the dry form: the plan, nothing changed.
release part index="test" dry="no": init
	uv run --no-sync python scripts/release "{{part}}" "{{index}}" "{{dry}}"

# Ruff (blocking), then the licensing check (an SPDX header or a REUSE.toml declaration on every file)
lint:
	uv run --no-sync ruff check packages tests scripts
	uv run --no-sync reuse lint

# Sort imports and apply ruff's safe fixes; review the diff
lint-fix:
	uv run --no-sync ruff check --fix packages tests scripts

# Pyright in standard mode over the workspace; zero errors
typecheck:
	uv run --no-sync pyright

# Each package's sources keep to the SDK's declared surfaces (the kit's own check, as a plugin
# author runs it); each package's tests/test_keeps_to_the_surface.py holds its sources and its
# tests to the same, inside `pytest`
surface-check:
	#!/usr/bin/env bash
	set -euo pipefail
	for p in {{packages}}; do
	  uv run --no-sync python -m cs_image_system.base.surface check "packages/$p/src"
	done

# The tests alone (`test` runs them after lint, the type check and the surface check)
pytest *ARGS:
	uv run --no-sync pytest {{ARGS}}

# Rewrite the golden from a stubbed run of the fixture, on purpose, after an intended
# change to the emission; then read every rewritten file
golden-regen:
	uv run --no-sync python tests/regen_golden.py

# The tests that need an AWS session (tests/live): never part of `test` or
# `full-test`; they fail, never skip, without a session; whatever they stand up they tear down
test-live:
	uv run --no-sync pytest tests/live -p cs_image_system.system.testing.strict

# Nothing in the tree must be unsafe for the open internet (the system's own scanner)
public-safe *ARGS:
	uv run --no-sync cs-image-system public-safe --tree . --config tests/fixture/cfg/_config.yml {{ARGS}}
