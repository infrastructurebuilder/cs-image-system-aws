# Configuration reference: the AWS family

This document is the reference for the configuration fields the AWS
provider family defines: the `aws` runtime, the `tofu` instance builder,
the AWS storage builders (`tf-aws-ebs`, `tf-aws-efs`, `tf-aws-s3`) and the
`s3` state backend. It is the one source for those fields. Everything else
in a configuration tree -- its files and load order, the fields every
builder and every runtime shares, networking, OS builders, images,
instances, storages, overlays and encrypted values -- is described in the
system's configuration reference,
[docs/CONFIGURATION.md](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md),
and a section number below (4.1, 4.2, 4.5, 5.1.1, 8.1, 8.2, 10, 11.4, 12a)
is that document's. These tables were moved here from that document's
sections 4.3, 4.5, 8.1, 8.2 and 10 when the family left that repository
(cs-image-system-3 specification 007).

The models are the source of truth:
[`aws_runtime_models.py`](../packages/aws-runtime-plugin/src/cs_image_system/aws_runtime/aws_runtime_models.py)
for the runtime,
[`tf_instance_models.py`](../packages/aws-tofu-ebs-instance-plugin/src/cs_image_system/aws_tofu_ebs_instance_plugin/tf_instance_models.py)
and
[`tf_storage_models.py`](../packages/aws-tofu-ebs-instance-plugin/src/cs_image_system/aws_tofu_ebs_instance_plugin/tf_storage_models.py)
for the OpenTofu builders, and
[`tf_s3_state_models.py`](../packages/aws-state-plugin/src/cs_image_system/aws_state_plugin/tf_s3_state_models.py)
for the backend. The examples are the family's fixture, under
[`tests/fixture/`](../tests/fixture/). Each package's README gives the
longer account of what every field feeds, its variations and its
failures ([aws-runtime-plugin](../packages/aws-runtime-plugin/README.md),
[aws-tofu-ebs-instance-plugin](../packages/aws-tofu-ebs-instance-plugin/README.md),
[aws-state-plugin](../packages/aws-state-plugin/README.md)).

As in the system's reference, an unknown key is an error, `type` is the
YAML key (the Python field is `type_`), and "required" means the load
refuses an entry without it.

## The `aws` runtime

An entry of `runtime_builders:` in `cfg/runtime-builders.yml` with
`type: aws`: `AwsCloudBuilderModel`. The fields common to every builder
([4.1](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#41-fields-common-to-every-builder))
and to every runtime
([4.2](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#42-fields-common-to-every-runtime))
apply as well.

| Field | Type | Default | Meaning and allowed values |
| --- | --- | --- | --- |
| `account_id` | str or null | null | the account (a number is coerced to a string) |
| `state_configuration` | str | `default` | a state backend ([section 10](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#10-cfgstate-backendsyml)); `default` inherits the runtime's, else the default backend |
| `ena_support` | bool or null | null | emitted into the amazon-ebs packer source when declared; unset, packer's default applies |
| `sriov_support` | bool or null | null | emitted into the amazon-ebs packer source when declared; unset, packer's default applies |
| `iam_instance_profile` | str or null | null | instance profile attached to build VMs when `session_instance_profile` is unset; with both set the SSM profile wins |
| `session_mechanism` | str or null | null | `ssm`: bakes and debug sessions go through SSM (the agent is baked into base images) |
| `session_instance_profile` | str or null | null | the profile attached to launched instances for SSM sessions |
| `ssh_username` | str | `default` | the bake ssh user for every image on this runtime that names none more specifically: step 4 of the bake-user order ([5.1.1](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#511-the-bake-ssh-user)); an entry's own `ssh_username` wins over it |
| `networking` | mapping or null | null | [4.5](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#45-networking) with the AWS additions below |
| `credentials` | mapping | `{}` | `AwsCredentials`: `profile_name`, `aws_access_key_id`, `aws_secret_access_key`, `aws_session_token` (all str or null). Values belong in the environment: name a profile, or carry `{{ ENV['…'] }}` templates. |

The AWS additions to `networking`
([4.5](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#45-networking)),
where `network` is a VPC id and `subnets[].subnet_id` a subnet id:

| Field | Type | Default | Meaning and allowed values |
| --- | --- | --- | --- |
| `security_group_ids` | | | **refused** at load: `addl_security_groups` is the list instances wear ([when this changed](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CHANGES.md#s63)) |
| `addl_security_groups` | list[str] | `[]` | existing groups every instance also wears; never modified |
| `ssh_ingress_security_group_ids` | list[str] | `[]` | groups whose members may SSH in; when set, port-22 ingress references only these groups, never a CIDR |

The default zone of `networking.availability_zones` is passed to the
instance root.

The AWS runtime checks the account's VPCs and security groups:
`networking.network` must be a VPC of the account (or `default`,
resolved to the default VPC); every security group must exist; more than
five in total is refused. A load reads them offline, from the recorded
`meta-state/runtime-facts.yaml`; `validate --online` and every real run
read the account with these credentials and record what they found, so
those need a live AWS session and a load does not.

The fixture's runtimes are `aws-east2-runtime` (the default),
`aws-east1` and `west1` in
[`tests/fixture/cfg/runtime-builders.yml`](../tests/fixture/cfg/runtime-builders.yml).

## The `tofu` instance builder

An entry of `instance_builders:` in `cfg/instance-builders.yml` with
`type: tofu`: `TofuInstanceBuilderModel`. One OpenTofu root per builder,
standing the instances of an `aws` runtime. How instance roots work for
every runtime, and the instance items they read, are the system's
[8.1](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#81-instance-builders)
and
[11.3](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#113-instances).

| Field | Type | Default | Meaning |
| --- | --- | --- | --- |
| common builder fields ([4.1](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#41-fields-common-to-every-builder)) | | | |
| `executable` | str or null | `tofu` | the tofu/terraform entry |
| `runtime` | str | `default` | the runtime instances stand on |
| `required_plugins` | list | `[]` | terraform providers: `{name (required), version (required), source, config}`; `config` is accepted and not read by the storage and instance builders |
| `state_configuration` | str | `default` | the state backend of this root; `default` inherits the runtime's, else the default backend |

[`tests/fixture/cfg/instance-builders.yml`](../tests/fixture/cfg/instance-builders.yml):

```yaml
---
instance_builders:
  - name: open-tofu
    type: tofu
    is_default: true
    runtime: aws-east2-runtime
    executable: open-tofu-1
    required_plugins:
      - name: aws
        source: hashicorp/aws
        version: '>= 4.0.0'
    state_configuration: s3-east2
```

## The AWS storage builders

Entries of `storage_builders:` in `cfg/storage-builders.yml` with `type:
tf-aws-ebs`, `tf-aws-efs` or `tf-aws-s3`: `TofuEbsStorageBuilderModel`,
`TofuEfsStorageBuilderModel` and `TofuS3StorageBuilderModel`. One OpenTofu
root per builder; each realizes one kind of storage on one `aws` runtime.
How storage roots work for every runtime, and the storage items they read,
are the system's
[8.2](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#82-storage-builders)
and
[11.4](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#114-storages).

Fields common to the three (`TofuStorageBuilderModel`):

| Field | Type | Default | Meaning |
| --- | --- | --- | --- |
| common builder fields ([4.1](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#41-fields-common-to-every-builder)) | | | |
| `executable` | str or null | `tofu` | |
| `runtime` | str | `default` | |
| `required_plugins` | list | `[]` | terraform providers, as for the instance builder |
| `state_configuration` | str | `default` | |
| `variables` | mapping | `{}` | typed inputs to the module call (below); a misspelt key is refused |

Per type:

| Type | Capability token | Attachment | POSIX | Own fields | `variables` keys |
| --- | --- | --- | --- | --- | --- |
| `tf-aws-ebs` | `ebs` | single instance | yes | `size: int = 100` (GB) | `volume_type: str`, `encrypted: bool`, `tags` |
| `tf-aws-efs` | `efs` | many | yes | — | `performance_mode: str`, `encrypted: bool`, `tags` |
| `tf-aws-s3` | `s3` | many | no | `bucket_name: str` (required) | `force_destroy: bool`, `tags` |

`variables.tags` are builder-wide default tags; a storage item's own tags
win key by key. Every other variable is passed only when set, so the
module's default applies otherwise. What the builder derives from the
storage item (name, groups, lifecycle, restore snapshot, placement) always
wins over `variables`.

The capability token is what a base image lists under `storage_types`.
Attachment cardinality is enforced: two instances attaching one `ebs`
storage is refused.

**Lifecycle declarations** (`lifecycle:` on a storage item, the system's
[11.4](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#114-storages))
are validated by the builder: `tf-aws-efs` accepts `ia_days` (one of 1, 7,
14, 30, 60, 90, 180, 270, 365) and `archive_days` (90, 180, 270, 365);
`tf-aws-s3` accepts `transition_days` (positive int), `storage_class` (one
of `STANDARD_IA`, `ONEZONE_IA`, `INTELLIGENT_TIERING`, `GLACIER_IR`,
`GLACIER`, `DEEP_ARCHIVE`; needs `transition_days`), `expire_days`
(positive int) and `prefix`, and needs at least one of `transition_days`
or `expire_days`. `tf-aws-ebs` refuses a `lifecycle`.

The requested state of a storage (`active`, `archived`, `destroyed`) is
realized by the builder: archived EBS is a tag-named snapshot with the
volume gone, and restore recreates it from the snapshot. A zone is
declared, never inferred from the subnet (the system's
[12a](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#12a-availability-zones)).

[`tests/fixture/cfg/storage-builders.yml`](../tests/fixture/cfg/storage-builders.yml):

```yaml
---
storage_builders:
  - name: aws-efs
    type: tf-aws-efs
    executable: open-tofu-1
    runtime: aws-east2-runtime
    state_configuration: s3-east1
    variables:
      performance_mode: generalPurpose
      encrypted: true
      tags:
        Project: MyProject
        Environment: Development
  - name: aws-ebs
    type: tf-aws-ebs
    executable: open-tofu-1
    is_default: true
    runtime: aws-east2-runtime
    state_configuration: s3-east1
    size: 100
    variables:
      volume_type: gp3
      encrypted: true
      tags:
        Project: MyProject
        Environment: Development
  - name: aws-s3
    type: tf-aws-s3
    executable: open-tofu-1
    runtime: aws-east2-runtime
    state_configuration: s3-east1
    bucket_name: noscsb-csis-test-514190660293-default-bucket
    variables:
      tags:
        Project: MyProject
        Environment: Development
```

## The `s3` state backend

An entry of `state_backends:` with `type: s3`: `TofuS3StateBuilderModel`.
How a root's backend resolves, where its state lives and when two roots
collide is the system's
[section 10](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#10-cfgstate-backendsyml).

| Field | Type | Default | Meaning and allowed values |
| --- | --- | --- | --- |
| common builder fields ([4.1](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md#41-fields-common-to-every-builder)) | | | `is_default` marks the backend `default` resolves to |
| `bucket` | str | required | the state bucket |
| `key` | str | required, non-empty | the key prefix; a trailing `/` is added |
| `region` | str | `us-east-2` | the bucket's region |
| `profile` | str or null | null | the AWS profile terraform uses for the backend |
| `encrypt` | bool | `false` | server-side encryption of the state objects |
| `use_lockfile` | bool | `true` | S3 lockfile locking |
| `executable` | str or null | null | the `cfg/executables.yml` entry these roots run; when declared `validate` refuses a name that is not in the list, and the entry is version-checked like any other; unset, nothing is checked |
| `allowed_account_ids`, `forbidden_account_ids` | list[str] | `[]` | backend argument, passed through when non-empty |
| `http_proxy`, `https_proxy` | str or null | null | backend argument, passed through when set |
| `no_proxy` | list[str] | `[]` | backend argument, passed through when non-empty as a comma string |
| `insecure` | bool | `false` | backend argument, passed through when true |
| `max_retries` | int | `5` | backend argument, passed through when not 5 |
| `shared_config_file`, `shared_credentials_file` | str or null | null | passed through when set, as `shared_config_files = [...]` / `shared_credentials_files = [...]` |
| `skip_credentials_validation`, `skip_region_validation`, `skip_requesting_account_id`, `skip_metadata_api_check`, `skip_s3_checksum` | bool | `false` | backend arguments, passed through when true |
| `use_dualstack_endpoint`, `use_fips_endpoint` | bool | `false` | backend arguments, passed through when true |
| `endpoints` | mapping or null | null | `{dynamodb, s3, sts, iam, sso}`; passed through as an object |
| `assume_role` | mapping or null | null | `{role_arn (required), duration, external_id, policy, policy_arns, session_name, source_identity, tags, transitive_tag_keys}`; passed through as an object |
| `assume_role_with_web_identity` | mapping or null | null | `{role_arn (required), duration, policy, policy_arns, session_name, web_identity_token, web_identity_token_file}`; passed through as an object |

Refused at load, each naming what to do instead: `access_key` and
`secret_key` (static keys never live in the tree: name a `profile` or an
`assume_role`), `skips_credentials_validation` (the old spelling; the
argument is `skip_credentials_validation`) and `required_plugins` (a
backend has no plugins). A nested object refuses a member it does not
know.

A root's location is `s3://<bucket>/<key>/<root name>.tfstate`; the backend
file carries `bucket`, `key`, `region`, `encrypt`, `use_lockfile` and the
profile; a consumer's data source `bucket`, `key`, `region` and the profile.
Both also carry every passed-through argument that is declared, so a
consumer reads the state the way the root writes it. A setting declared
encrypted is written as its ciphertext and restored in the private copy
tofu runs from. A root's `state_configuration` may name a backend by its
`name` or by one of its `aliases`.

The family's fixture binds its storage roots to `s3-east1` and its
instance root to the default `s3-east2`, so its golden carries both
buckets.
[`tests/fixture/cfg/state-backends.yml`](../tests/fixture/cfg/state-backends.yml)
and [`tests/fixture/cfg/state-backends-2.yml`](../tests/fixture/cfg/state-backends-2.yml):

```yaml
---
state_backends:
  - name: s3-east1
    type: s3
    encrypt: true
    bucket: my-east1-tfstate-bucket
    key: statefiles/csia/
    region: us-east-1
    profile: noaa
---
state_backends:
  - name: s3-east2
    type: s3
    encrypt: true
    is_default: true
    bucket: noaa-ioos-cloud-sandbox-tfstate
    key: statefiles/csia-image-system-test/
    region: us-east-2
    profile: noaa
```
