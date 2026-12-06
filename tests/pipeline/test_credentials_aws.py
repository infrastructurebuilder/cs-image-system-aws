# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The AWS runtime's own credentials class: a declared ``credentials``
block reaches the model and converts to the mapping every consumer wants
(boto3's keyword arguments, the ``--profile`` flag); unset fields are
omitted rather than passed as ``None``; and the AWS client configuration
passes the declared values through with the runtime's region.

Carried from cs-image-system-3's ``tests/test_credentials.py`` as of
v0.1.18.dev1 (specification 007, T040): the cases marked aws-only there,
every assertion as it was. The file's other cases (a typo inside
credentials, absent credentials, the type argument) are the core's and
stay there, proven on docker and the cloud double.
"""
from __future__ import annotations

from cs_image_system.engine.loader import installed_registry
from cs_image_system.engine.orchestrator import PydanticConverter


def _aws_model():
    from cs_image_system.aws_runtime.aws_runtime_models import AwsCloudBuilderModel
    return AwsCloudBuilderModel


def _converter():
    """A converter over a registry of the call's own, the installed plugins
    loaded into it: what it structures is registered there and nowhere else."""
    return PydanticConverter(installed_registry())


def _base(name: str) -> dict:
    """One runtime entry; each test names its own."""
    return {"name": name, "type": "aws", "region": "us-east-2",
            "default_machine_type": "t3.micro"}



# aws-only (T040 carries it): AWS's own credentials class and its fields. The
# core rule, a declared field reaching the model as a mapping, is proven on the
# cloud double's own class (packages/system/tests/test_cloud_double_credentials_and_sessions.py).
def test_declared_credentials_reach_the_model_and_convert_to_a_mapping():
    m = _converter().structure({**_base("cred-a"), "credentials": {"profile_name": "noaa"}}, _aws_model())
    assert m.credentials.profile_name == "noaa"
    # every consumer wants a mapping (boto3 kwargs, the --profile flag)
    assert m.get_credentials() == {"profile_name": "noaa"}


# aws-only (T040 carries it): AWS's own optional fields. The core rule is proven
# on the cloud double's own class (packages/system/tests/test_cloud_double_credentials_and_sessions.py).
def test_unset_fields_are_omitted_rather_than_passed_as_none():
    """A client library must not receive aws_access_key_id=None."""
    m = _converter().structure({**_base("cred-c"), "credentials": {"profile_name": "noaa"}}, _aws_model())
    assert m.get_credentials() == {"profile_name": "noaa"}
    assert "aws_access_key_id" not in m.get_credentials()


# aws-only (T040 carries it): the AWS client configuration is AWS's own.
def test_the_aws_client_config_passes_the_declared_values_through():
    m = _converter().structure({**_base("cred-e"), "credentials": {"profile_name": "noaa"}}, _aws_model())
    cfg = m.self_to_aws_client_config()
    assert cfg["profile_name"] == "noaa"
    assert cfg["region_name"] == "us-east-2"
