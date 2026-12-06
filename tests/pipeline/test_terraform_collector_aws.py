# SPDX-FileCopyrightText: 2026 Mykel Alvis <mykelalvis@infrastructurebuilder.org>
#
# SPDX-License-Identifier: Apache-2.0

"""The S3 backend kind's own renderings in the run-scoped Terraform
collector: a root bound to an S3 backend gets the backend file with the
bucket, the key under the prefix, the region, encryption, the lockfile and
the profile; the emitted key is normalised; and the backend record carries
exactly what a migration needs.

Carried from cs-image-system-3's ``tests/test_terraform_collector.py`` as
of v0.1.18.dev1 (specification 007, T040): the cases marked AWS-only there,
every assertion as it was. The collector's own rules are the core's and
stay there, proven on the ``local`` backend kind.
"""
import pytest

from cs_image_system.hashicorp_utils.collector import BackendRegistration, TerraformCollector


@pytest.fixture
def col():
    return TerraformCollector()          # backends off, as a fresh tree's


def s3_registration(name: str = "s3-east2", bucket: str = "my-bucket", region: str = "us-east-2",
                    key_prefix: str = "statefiles/csia/", encrypt: bool = True, use_lockfile: bool = True,
                    profile: str | None = "noaa", is_default: bool = True) -> BackendRegistration:
    """An S3 registration as the S3 plugin builds one (the collector
    itself knows no S3 field; the kind renders the settings). Used by the
    AWS-only cases alone."""
    from cs_image_system.aws_state_plugin.tf_s3_state_models import S3_KIND
    return BackendRegistration(
        name=name, type="s3", kind=S3_KIND, is_default=is_default,
        settings={"bucket": bucket, "region": region, "key_prefix": key_prefix, "encrypt": encrypt,
                  "use_lockfile": use_lockfile, "profile": profile})


@pytest.fixture
def s3_backend():
    return s3_registration()




def test_backend_config_file_contents(col, s3_backend, monkeypatch):
    """AWS-only (specification 007, T040): the S3 kind's backend file."""
    monkeypatch.setattr(col, "backends_enabled", lambda: True)
    col.register_backend(s3_backend)
    col.set_backend("open-tofu", "s3-east2")
    lines = col.generate_backend_config("open-tofu")
    body = "\n".join(lines)
    assert 'bucket = "my-bucket"' in body
    assert 'key = "statefiles/csia/open_tofu.tfstate"' in body
    assert 'region = "us-east-2"' in body
    assert "encrypt = true" in body and "use_lockfile = true" in body
    assert 'profile = "noaa"' in body


def test_the_emitted_key_is_normalised(col, monkeypatch):
    """AWS-only (specification 007, T040): the S3 kind's key rendering."""
    monkeypatch.setattr(col, "backends_enabled", lambda: True)
    col.register_backend(s3_registration(name="odd", bucket="b", key_prefix="statefiles//x/"))
    col.set_backend("open-tofu", "odd")
    assert 'key = "statefiles/x/open_tofu.tfstate"' in "\n".join(col.generate_backend_config("open-tofu"))


def test_the_s3_backend_record_carries_what_a_migration_needs(col, s3_backend, monkeypatch):
    """AWS-only (specification 007, T040): the S3 kind's exact field set."""
    monkeypatch.setattr(col, "backends_enabled", lambda: True)
    col.register_backend(s3_backend)
    col.set_backend("open-tofu", "s3-east2")
    rec = col.backend_record("open-tofu")
    assert rec == {"backend": "s3-east2", "type": "s3", "location": "s3://my-bucket/statefiles/csia/open_tofu.tfstate",
                   "bucket": "my-bucket", "key": "statefiles/csia/open_tofu.tfstate", "region": "us-east-2",
                   "encrypt": True, "use_lockfile": True, "profile": "noaa"}
    assert col.backend_record("never-bound") is None
