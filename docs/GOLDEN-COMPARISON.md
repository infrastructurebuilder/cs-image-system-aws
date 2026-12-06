# The family's golden against the shared golden it came from

This is the record of cs-image-system-3's specification 007, task T039
(FR-009; Constitution IV): this repository's golden (`tests/golden/`),
generated once by `just golden-regen` over the family's own fixture
(`tests/fixture/`, task T035), compared file by file with the shared golden
of cs-image-system-3 as it stood at `a4bd4c83`
(`tests/fixtures/golden/`), before that repository's phase 1 moved anything.
Every difference is listed below with its explanation.

Compared on 2026-12-05, on branch `wt/007-build` at the commit that added the
golden (task T038). The system came from TestPyPI at 0.1.18.dev1 (contract
0.5.6, kit 0.2.7, Terraform line 0.2.6); the family's code is what
cs-image-system-3 released as 0.1.18.dev1. Each file was read from
cs-image-system-3 with `git show a4bd4c83:tests/fixtures/golden/<path>` and
compared byte for byte with the file of the same path here.

## In short

| Files | Here | There (`a4bd4c83`) | Identical | Different | Explained by |
| --- | ---: | ---: | ---: | ---: | --- |
| The AWS family's 58 (below) | 58 | 58 | 57 | 1 | the docker volume's storage root is not declared here |
| Run scripts, meta-state and ignores (the shared 17) | 17 | 17 | 11 | 6 | only docker's lines are gone |
| Docker's 26 | 0 | 26 | | | the docker family's, not carried (T035) |
| **All** | **75** | **101** | **68** | **7** | |

Nothing of the AWS family's emission moved: every AWS line of every file is
byte for byte what it was. The one AWS file that differs lost a block that
named the docker volume, and every other difference is a docker line gone.

## The 58 files of the AWS family

The files under `generated/base-image/pckr-ebs-ans` (7),
`generated/instance-image/pckr-ebs-ans` (31),
`generated/instance-image/some-other-builder` (5),
`generated/instance-image/open-tofu` (6), `generated/storage/aws-ebs` (3),
`generated/storage/aws-efs` (3) and `generated/storage/aws-s3` (3).

57 are identical. One differs:

### `generated/instance-image/open-tofu/instance-generation/open-tofu-instance-generation.tf`

There, after the `aws_s3` remote state, the root carried one more block:

```hcl
data "terraform_remote_state" "docker_volume" {
    backend = "local"
    
    config = {
        path = "../../../../state/docker_volume.tfstate"
    }
}
```

Here it does not. **Why**: the instance root reads the remote state of every
storage workspace of the tree that holds a storage, whatever its runtime
(`cs_image_system.tofu_roots.tofu_instance_builder`: "a remote-state
datasource per storage workspace so instances can bind to storage outputs").
The shared fixture declared the docker volume's storage builder
(`docker-volume`, holding `container_data`), so the AWS instance root read
its state; the family's fixture declares only the three AWS storage builders
(`aws-efs`, `aws-ebs`, `aws-s3`), whose three blocks are unchanged. Nothing
in the AWS instance root used the docker volume's outputs: no instance on
`open-tofu` attaches `container_data`.

## The shared 17: run scripts, meta-state and ignores

Identical (11): the seven `.gitignore` files (`generated/`,
`generated/base-image/`, `generated/identity/`, `generated/instance-image/`,
`generated/release/`, `generated/retention/`, `generated/storage/`),
`generated/final_execution.sh`, `generated/release/releases.yaml`,
`generated/release/run-release.sh` and `meta-state/identity.yaml`.

Different (6), each by docker's lines alone; every AWS line is unchanged and
in its place:

### `generated/base-image/run-base-image.sh`

One line gone, the docker base's bake:

```sh
( cd "pckr-docker/image-generation/block-000" && cd "$(cs-image-system materialize . --root-dir "$CSIS_ROOT")" && DOCKER_CONTEXT=csis-fixture-daemon /usr/local/bin/packer build . )
```

**Why**: the docker base (`rh10-container`) and its image builder
(`pckr-docker`) are not in the family's fixture.

### `generated/instance-image/run-instance-image.sh`

Six lines gone: the state comment `# state: workspace tofu-docker ->
local://state/tofu_docker.tfstate`, the docker image's bake (`pckr-docker`,
`block-000`), and the four steps of the `tofu-docker` instance root (`rm -f
tfplan`, `tofu init`, `tofu plan`, `cs-image-system gate-plan`).

**Why**: the docker image (`imgfile-container`), its instance
(`container-test`) and the instance builder `tofu-docker` are not in the
family's fixture.

### `generated/storage/run-storage.sh`

Five lines gone: the state comment `# state: workspace docker-volume ->
local://state/docker_volume.tfstate` and the four steps of the
`docker-volume` storage root (`rm -f tfplan`, `tofu init`, `tofu plan`,
`cs-image-system gate-plan`).

**Why**: the storage builder `docker-volume` and its storage
(`container_data`) are not in the family's fixture.

### `meta-state/launch-params.yaml`

The `container-test` entry gone (23 lines: its build, group `pxgroup`,
hostname `container-test-001`, image `imgfile-container`, machine type
`small`, its `container_data` mount on `docker-volume`, its run, session
`exec` and user-data hash). The entries of `test` and `test2` are unchanged.

**Why**: the instance `container-test` is not in the family's fixture.

### `meta-state/state-locations.yaml`

Two workspaces gone, each six lines: `docker-volume` and `tofu-docker`, both
on the backend `local-dev` (`local://state/docker_volume.tfstate`,
`local://state/tofu_docker.tfstate`). The AWS workspaces (`aws-ebs`,
`aws-efs`, `aws-s3` on `s3-east1`, `open-tofu` on `s3-east2`) are unchanged.

**Why**: the docker roots are not in the family's fixture, and neither is the
local backend `local-dev` (`cfg/state-backends-3.yml` there), which only
they used.

### `meta-state/storage.yaml`

The `container_data` entry gone (16 lines: builder `docker-volume`, plugin
`tf-docker-volume`, type `volume`, attached to `container-test`, group
`pxgroup`). The entries of `default-bucket`, `efs-storage` and `mnt_data`
are unchanged.

**Why**: the storage `container_data` is not in the family's fixture.

## Docker's 26, not carried

Present there, absent here, as T035 meant: `generated/base-image/pckr-docker`
(5), `generated/instance-image/pckr-docker` (14, with its `csis-mods`),
`generated/instance-image/tofu-docker` (4) and
`generated/storage/docker-volume` (3). They are the docker family's, which
stays in cs-image-system-3.
