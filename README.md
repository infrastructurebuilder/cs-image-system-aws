# cs-image-system-aws

The AWS provider family for
[cs-image-system](https://github.com/infrastructurebuilder/cs-image-system-3):
the plugins that make Amazon EC2 a place where images are baked and
instances run, the OpenTofu roots for its instances and its EBS, EFS and
S3 storages, and an S3 state backend. The family moved here from the
system's repository (its specification 007), and releases on its own
version line, from 0.2.0. The files' history came with them, and it is on
the kept branch `feature/007-relocate-aws-provider`: `develop` took the
move as one squashed commit, so `git log develop -- packages/` starts
there. Read the history with
`git log feature/007-relocate-aws-provider -- packages/`.

## The family

Three distributions, released together under one number:

| Distribution | Import package | Provides | Entry points |
| --- | --- | --- | --- |
| [`cs-image-system-aws-runtime-plugin`](packages/aws-runtime-plugin/README.md) | `cs_image_system.aws_runtime` | the `aws` runtime type: vendor AMIs resolved by owner and filter, the `amazon-ebs` packer source, SSM sessions, the state query, power state and the instance hooks on EC2; the AWS section of the bootstrap; the AWS terraform modules and the AWS image sources, as package data; the family's test stubs (`cs_image_system.aws_runtime.testing`) | `cs_image_system.plugins.runtime`: `aws_plugin`; `cs_image_system.bootstrap`: `aws`; `cs_image_system.modules`: `modules` |
| [`cs-image-system-aws-tofu-ebs-instance-plugin`](packages/aws-tofu-ebs-instance-plugin/README.md) | `cs_image_system.aws_tofu_ebs_instance_plugin` | the OpenTofu builders: the `tofu` instance builder and the `tf-aws-ebs`, `tf-aws-efs` and `tf-aws-s3` storage builders | `cs_image_system.plugins.instance`: `aws-tofu-ebs-instance-plugin` |
| [`cs-image-system-aws-state-plugin`](packages/aws-state-plugin/README.md) | `cs_image_system.aws_state_plugin` | the `s3` state backend | `cs_image_system.plugins.state`: `aws_state_plugin` |

The OpenTofu plugin depends on the runtime at the family's exact number;
each package depends on the parts of the system's SDK it uses (the
contract, the kit, the Terraform libraries) by range.

Each distribution's namespace, the prefix a configuration may write
before one of its words, is its name without `cs-image-system-` and
`-plugin`: `aws-runtime`, `aws-tofu-ebs-instance` and `aws-state`. A word
written qualified (`aws-runtime/aws`, `aws-tofu-ebs-instance/tofu`,
`aws-state/s3`) works as the bare word does.

**Renamed on 2026-12-04, in the system's 0.1.17.dev1** (cs-image-system-3
specification 016), so that the family's three names all begin with
`aws`:

| Before | From 0.1.17.dev1 |
| --- | --- |
| `cs-image-system-tf-ebs-instance-plugin`, namespace `tf-ebs-instance` | `cs-image-system-aws-tofu-ebs-instance-plugin`, import `cs_image_system.aws_tofu_ebs_instance_plugin`, namespace `aws-tofu-ebs-instance` |
| `cs-image-system-tf-s3-state-plugin`, namespace `tf-s3-state` | `cs-image-system-aws-state-plugin`, import `cs_image_system.aws_state_plugin`, namespace `aws-state` |

The old projects keep their last versions on the index and take no
further release. The type words a configuration writes bare (`aws`,
`tofu`, `tf-aws`, `tf-aws-ebs`, `tf-aws-efs`, `tf-aws-s3`, `s3`) did not
change; only a word written qualified takes the new namespace, and one
written with a former namespace is refused, naming the installed form.

## Installing

An operator installs the family through the system's own `aws` extra:

```sh
uv tool install 'cs-image-system[aws]'
```

In the system's tree the extra names the family's three distributions by
a range on their releases; each release of the system pins them exactly,
at the family's newest TestPyPI release inside that range, so a new
release of the family reaches an install with the system's next release.
The system's operations guide states the install once, with every
provider's extra and the index form a release takes:
[OPERATIONS.md, "Installing a release"](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/OPERATIONS.md#installing-a-release).

**A known defect, carried.** The system's `complete` starter does not
dry-run on its runtime `aws-east1`: an AWS chain names a parent with no
build there. It moved here with the code, unchanged; the
[runtime's README](packages/aws-runtime-plugin/README.md#known-defect-carried)
says what it is.

## Building and testing

The [`Justfile`](Justfile) is the one entry point; `just --list` names
every target.

```sh
just init         # once, idempotent: the environment exactly as uv.lock has it
just test         # lint, the type check, each package's surface check, the unit, tooling and pipeline tests and the golden
just full-test    # `test`, then the low end of the SDK ranges
```

The starters that declare AWS (`standard-aws`, `standard-aws-posix`,
`complete`) are the system's own data, so they are rendered, validated
and dry-run in cs-image-system-3 (`just test-cloud-starters` there), with
this family layered in from the index; `full-test` here renders none.

The family's floor on the system is the lower bound of the ranges on the
system's packages in the root [pyproject.toml](pyproject.toml). After a
system release, moving the floor to it is an edit of those ranges, then
`just lock`. TestPyPI lists a release minutes before it can install it, so
the recipes wait, ten minutes at most each, until what they need can be
installed, asked of `uv` itself twice in a row
([scripts/installable](scripts/installable)):

- `just lock` waits for the floors, then locks.
- `just init` (which CI runs) waits for every version `uv.lock` takes
  from TestPyPI (what it installs; the lock already meets the floors),
  then installs the lock.
- `just lock-upgrade` waits for the newest release each of the manifest's
  ranges allows (the ranges as written, so one TestPyPI lists but does
  not yet serve is waited for), upgrades the lock, then waits for every
  version the new lock takes from TestPyPI; at that last bound it says
  `uv.lock` is already rewritten. It does not wait for the floors: an
  upgrade installs none of them. A release TestPyPI has not listed at all
  is not waited for, since nothing says it exists: the upgrade may keep
  an older one, and a later `just lock-upgrade` picks it up.

After a release, `just published <version>` waits for the family's own
three (below). Nothing is rerun by hand for TestPyPI's lag.

Everything of the system the family needs comes from the package index
by range: the SDK as the packages' dependencies, and the command line
with its test kit and the core plugins the fixture declares as the
workspace's `dev` group ([pyproject.toml](pyproject.toml)). Nothing here
reads another repository's checkout, and nothing here installs another
provider family or the Okta plugin: the fixture's groups are the core's
POSIX identity.

The tests run under the test kit's strict session: a run that collects
nothing or skips anything fails. The pipeline tests
([tests/pipeline](tests/pipeline)) drive stubbed runs over the family's
own fixture ([tests/fixture](tests/fixture)), with the family's own stubs
standing in for AWS, and compare the emission with its golden
([tests/golden](tests/golden)). The cases that moved here from
cs-image-system-3's suite are named, each with what it asserts, in
[docs/CARRIED.md](docs/CARRIED.md). After an intended change to the
emission, `just golden-regen` rewrites the golden; read every rewritten
file before committing it.

`just test-live` runs the tests that need an AWS session
([tests/live](tests/live)): `validate --online` against the fixture's
account, read-only, on the profile its runtimes name. It is never part of
`test` or `full-test`; without a session its tests fail rather than skip.

### The `live` job and its AWS identity

CI runs the same live tests in its `live` job
([.github/workflows/ci.yml](.github/workflows/ci.yml)), and only when the
workflow is dispatched by hand with its `live` input set. No push and no
pull request runs it.

```sh
gh workflow run CI --ref develop -f live=true
gh run watch                        # choose the run just started
```

On your local machine the session is your own login. The job has none to
open, so it needs an AWS identity of its own, in two parts:

- **One repository secret, `AWS_ROLE_ARN`**: the ARN of a READ-ONLY role
  in the fixture's account. It is the only secret the job reads (the
  fixture's age identity is committed beside the fixture). When the
  secret is missing or empty the job fails at its gate step with a line
  that names it, and no later step runs.
- **A role that trusts this repository.** The job takes the role through
  GitHub's OIDC federation, with no stored key, so the role's trust
  document must admit this repository's subject:
  `repo:<owner>/<name>:*`, and, in an organisation that customises the
  subject, the id-bearing form
  `repo:<owner>@<owner id>/<name>@<repository id>:*` as well.
  `gh api repos/<owner>/<name> --jq '"\(.owner.id) \(.id)"'` prints the
  two ids. Both forms carry the repository's name, so a rename changes
  both, and the repository's id changes when a repository is deleted and
  made again. The trust has to follow either change; until it does, the
  step "Federated AWS credentials" fails, because AWS refuses the role.

The role reads and never writes. The tests run `validate --online`, which
asks the account for the networks the fixture declares; the calls are
named in the runtime plugin's README, under "IAM permissions for the
caller"
([packages/aws-runtime-plugin/README.md](packages/aws-runtime-plugin/README.md)).
Nothing is created and nothing is billed. The workflow writes the
federated keys under the profile the fixture's runtimes name (`noaa`),
because a named profile must itself carry the credentials.

**In the upstream repository** the role is `csis-github-readonly`: the
read-only role of the reference configuration's CI
([cs-image-system-testconfig](https://github.com/infrastructurebuilder/cs-image-system-testconfig)),
which this repository shares. That repository's bootstrap root maintains
the role, so the trust is declared there and never edited by hand. This
repository's two subjects are the `read_extra_subjects` line of its
[bootstrap.yaml](https://github.com/infrastructurebuilder/cs-image-system-testconfig/blob/develop/bootstrap.yaml).
A change to the trust is a change to that line, then that repository's
`just record` and an apply of its bootstrap root (the "Apply" section of
its
[generated/bootstrap/README.md](https://github.com/infrastructurebuilder/cs-image-system-testconfig/blob/develop/generated/bootstrap/README.md)).
A trust changed in the console or with the AWS CLI alone is put back by
that root's next apply. The secret is set once, from the role's ARN, in a
checkout of this repository:

```sh
gh secret set AWS_ROLE_ARN \
  --body "$(aws iam get-role --role-name csis-github-readonly --query Role.Arn --output text)"
```

**A fork** holds neither part: no secret, and no role that trusts it. Its
ordinary CI needs neither and passes as it is; a `live` run dispatched in
a fork fails at the gate, as it is meant to. The fixture declares the
networks of one account, and the online check refuses a network the
account does not hold, so a fork that wants a live proof of its own needs
a read-only role in its own account and a fixture that declares that
account's networks.

## Releasing

```sh
just release <part>                 # full-test, then a commit and the tag v<version>
git push origin HEAD v<version>     # the tag's push publishes the three
just published <version>            # waits until the three can be installed
```

`<part>` is `major`, `minor`, `patch` or an explicit version. The release
moves the family's one number in the three manifests, refuses a version
either index ever held for any of them, moves the lock to the newest
releases the ranges allow (`just lock-upgrade`) and runs `full-test`,
builds, then commits and tags `v<version>`. `yes` as a third argument is the dry form:
the plan, with nothing changed.

Pushing the tag publishes the release: the `Publish` workflow uploads the
three to TestPyPI (alone until 1.0: PyPI keeps its last versions), by
trusted publishing, so no upload token is stored anywhere. `just
published <version>` then waits, an hour at most, until the three can be
installed from TestPyPI, and says so. [docs/RELEASING.md](docs/RELEASING.md)
says how that trust is set up on each index and in the repository, how a
project new to the index is created (by one upload with an Owner's token,
typed and stored nowhere), and what a fork must change to publish under
names of its own.

## Documents and specifications

- [docs/CONFIGURATION.md](docs/CONFIGURATION.md): the fields of the `aws`
  runtime, the `tofu` instance builder, the `tf-aws-ebs`, `tf-aws-efs` and
  `tf-aws-s3` storage builders and the `s3` state backend, the one source
  for them.
- [docs/RELEASING.md](docs/RELEASING.md): how a release is cut and
  published, setting up trusted publishing, creating a project new to the
  index, and releasing a fork.
- [docs/CARRIED.md](docs/CARRIED.md): the test cases carried here from
  cs-image-system-3, and [docs/GOLDEN-COMPARISON.md](docs/GOLDEN-COMPARISON.md):
  this golden compared, file by file, with the shared one it came from.
- The package READMEs, linked in the table above: each package in depth,
  from what it registers to how it fails.
- [specs/](specs/README.md): the family's specifications (Spec Kit),
  under its [constitution](.specify/memory/constitution.md); the index
  says each one's state.
- The system's documents for everything else: the
  [operations guide](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/OPERATIONS.md),
  the rest of the
  [configuration reference](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md),
  and how a provider depends on the SDK
  ([WRITING_A_PROVIDER.md](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/WRITING_A_PROVIDER.md#how-it-depends-on-the-sdk)).

## Licence

Apache-2.0 ([LICENSE](LICENSE)). Every file carries an SPDX header or is
declared in [REUSE.toml](REUSE.toml); `just lint` runs `reuse lint`.
