# The AWS family's test fixture

This tree is **owned by the tests** and is not a live configuration. Its
layout is that of a real configuration root; nothing here changes because
a cloud changed, and no run ever commits into it or applies it.

It is the AWS part of cs-image-system-3's shared fixture
(`tests/fixtures/config`) as it stood at `a4bd4c83`, before that
repository's specification 007 moved the AWS family here (task T035):

- every AWS declaration, unchanged: the three `aws` runtimes
  (`aws-east2-runtime`, the default; `aws-east1`; `west1`), the
  `packer-ebs` image builders (`pckr-ebs-ans`, `some-other-builder`), the
  `tofu` instance builder (`open-tofu`), the `tf-aws-ebs`, `tf-aws-efs` and
  `tf-aws-s3` storage builders, the two `s3` state backends
  (`cfg/state-backends.yml`, `cfg/state-backends-2.yml`), the OS builders
  and base images the AWS chains bake from, `images/image1.yaml` to
  `image4.yaml`, the instances `test` and `test2`, `storages/storage0.yaml`
  and the tree's layer of the image-source catalog
  (`cfg/image-sources.yml`);
- what names no provider, unchanged: `cfg/_config.yml`, the mod builders,
  the tools in `cfg/executables.yml`, the four modification files at the
  root and the rosters under `groups/`;
- nothing of another provider: the docker runtime, its builders, its base,
  image, instance and volume, and the local state backend only they used,
  stayed behind.

Its groups and users are the core's POSIX identity (the
`posix-identity-plugin`'s `posix-local` and `posix-users`), never Okta.
The rosters are encrypted entry by entry as `ENC[age:...]` values to the
fixture's own TEST identity, `.age-identity` (committed on purpose; its
public key is `.age-recipient` and `cfg/_config.yml`
`encryption.recipients`). Encrypting with a committed key protects
nothing — it exercises the mechanism — so the people are **synthetic**
personas on example domains.

- `tests/pipeline/family.py:copy_config` copies it into a temporary
  directory for every test, with the network facts record a real run
  would have written; the AWS family's own stubs
  (`cs_image_system.aws_runtime.testing`) answer every call to AWS.
- `tests/golden/` is exactly what `run --all` emits over it; a change here
  moves the golden (`just golden-regen`, then read every rewritten file).
- The four modification files at the root (`setup_dask.yml`,
  `setup_data_science.yml`, `modify_image.yml`, `mod_image.sh`) are
  provisioned content whose hash is part of image lineage: editing even a
  comment in them moves the golden.
- The overlays under `overlays/` are test devices: nothing reads them
  unless an invocation names one with `--overlay`.
