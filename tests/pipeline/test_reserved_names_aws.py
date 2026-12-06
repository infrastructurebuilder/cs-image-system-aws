# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS family's own model classes (its runtime, its image and instance
builders, its storages, its s3 backend), as this family's fixture loads
them, refuse every reserved word, in every spelling, as a name and as an
alias.

Carried from cs-image-system-3's ``tests/test_reserved_names.py`` as of
v0.1.18.dev1 (specification 007, T040): the case marked AWS-only there,
every assertion as it was. The file's other cases (the core's model
classes, the overlay and reference refusals, the words themselves) are the
core's and stay there.
"""
from __future__ import annotations

import dataclasses
from typing import Any

from family import FIXTURE_CONFIG, load_context, stub_environment

from cs_image_system.contract.constants import OOPS_DEFAULTS
from cs_image_system.engine.reserved_names import is_reserved


def _variants(word: str | None) -> list[str | None]:
    if word is None:
        return [None]
    if word == "":
        return ["", "   "]
    return [word, word.upper(), word.capitalize(), f"  {word} "]


VARIANTS = [v for w in OOPS_DEFAULTS for v in _variants(w)]


#: the AWS family's packages, whose model classes the AWS-only case counts (spec 007)
AWS_MODULES = ("cs_image_system.aws_runtime", "cs_image_system.aws_tofu_ebs_instance_plugin",
               "cs_image_system.aws_state_plugin")


def _loaded_models(ctx) -> dict[type, Any]:
    seen: dict[type, Any] = {}
    for instances in ctx.reg.instances.values():
        for inst in instances.values():
            model = getattr(inst, "model", inst)
            if dataclasses.is_dataclass(model) and hasattr(model, "name"):
                seen.setdefault(type(model), model)
    return seen


# AWS-only (specification 007): the AWS family's own model classes (its runtime, its image and instance
# builders, its storages, its s3 backend) refuse every word too; T040 carries it.
def test_every_aws_model_class_refuses_every_word_as_a_name_and_an_alias(monkeypatch):
    stub_environment(monkeypatch)
    models = _loaded_models(load_context(FIXTURE_CONFIG))
    aws = {cls: model for cls, model in models.items() if cls.__module__.startswith(AWS_MODULES)}
    # 28 classes in cs-image-system-3's shared fixture, whose docker entries loaded five more; 23 here
    assert len(models) >= 23 and len(aws) >= 6, sorted(cls.__name__ for cls in aws)
    assert _accepted(aws) == []


def _accepted(models: dict[type, Any]) -> list[str]:
    """Every reserved word one of ``models``' classes takes as a name or an alias."""
    accepted: list[str] = []
    for cls, model in models.items():
        for value in VARIANTS:
            try:
                built = dataclasses.replace(model, name=value)
            except Exception:
                pass                                     # refused
            else:
                if is_reserved(built.name):
                    accepted.append(f"{cls.__name__} name={value!r} -> {built.name!r}")
            if not isinstance(value, str):
                continue
            try:
                built = dataclasses.replace(model, aliases={value})
            except Exception:
                pass
            else:
                accepted.append(f"{cls.__name__} alias={value!r}")
    return accepted
