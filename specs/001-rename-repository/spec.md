# Feature Specification: The AWS family's repository is named cs-image-system-aws-plugin

**Feature Directory**: `specs/001-rename-repository`

**Feature Branch**: `feature/001-rename-repository` (to be created from `develop` when planning starts)

**Created**: 2026-12-06

**Status**: Drafted, 2026-12-06; amended the same day (the `live` job's
access to AWS: FR-008, SC-005)

**Input**: User description: "rename repo to cs-image-system-aws-plugin" (the operator, 2026-12-06, for this repository).

**Users served**: a plugin author who maintains or forks the family and finds it by the
name its siblings follow; operators and an adopting team, who follow the
system's documents to the family's repository; the operator who
releases the family, whose release must keep publishing.

**Advances (GOALS.md)**: none: a repository's name serves no founding
requirement of the system; it makes this repository named the way the
system's other plugin repositories are, so a reader finds it where the
name says it is.

## Clarifications

### Session 2026-12-06

- Q: The read-only AWS role this repository's `live` job takes admits
  the repository by its name, so the rename cuts the job off from the
  role with no check failing. Does this specification cover that? → A:
  Yes (the operator, "add the trust to the aws rename spec"): the
  role's trust follows the rename, the former name leaves it, and one
  dispatched `live` run on the renamed repository proves it (FR-008,
  SC-005). The change of access itself is the operator's.

## Why

The AWS provider family moved into `infrastructurebuilder/cs-image-system-aws`
from cs-image-system-3 (specification 007 there) and released its 0.2.0
from it. The repositories of the system's plugins carry the kind of thing
they hold in their names (`cs-image-system-packer-plugin`,
`cs-image-system-azure-plugin`, and the Okta plugin's and the Google
Cloud family's, which are being renamed the same way). The repository is
renamed `infrastructurebuilder/cs-image-system-aws-plugin`.

A repository's name is written in more places than the repository: in
this repository's own documents, manifests (each package's links) and
release workflow; in the system's documents, mechanism and tests, which
cs-image-system-3's specification 007 is still writing (its phase 3
names this repository as the AWS family's home); in the index's
record of who may publish the family's packages, which names this
repository since the family's first release; and in the trust of the
read-only AWS role this repository's `live` job takes, which admits the
repository by its name since 2026-12-06 (cs-image-system-3's
specification 007, T087). A rename that leaves any of these behind
leaves a wrong statement, a broken link, a release that can no longer
publish, or a live check that can no longer sign in.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The family is found by its new name (Priority: P1)

A plugin author, an operator or an adopting team follows a link or a
name from the system's documents, a starter or this repository's own
documents, and arrives at the family's repository under its new name.

**Why this priority**: this is the rename.

**Independent Test**: the repository answers at its new address; a
search of the system's repositories finds no statement naming the old
address as the family's home.

**Acceptance Scenarios**:

1. **Given** the renamed repository, **When** someone opens
   `github.com/infrastructurebuilder/cs-image-system-aws-plugin`,
   **Then** they reach the family's repository with its full history,
   branches, tags and settings.
2. **Given** an old link (`.../cs-image-system-aws`) in a place no one
   could correct (a fork, a bookmark, an old release's metadata), **When**
   it is followed, **Then** it still reaches the repository.
3. **Given** the documents, manifests, starters and tests of this
   repository and of the system's other repositories, **When** they name
   the family's repository, **Then** they name it
   `cs-image-system-aws-plugin`.

---

### User Story 2 - A release still publishes (Priority: P2)

The operator who releases the family cuts its next release after the
rename, and it publishes as releases did before: from the repository's
own workflow, with no upload token anywhere.

**Why this priority**: a rename that stops publishing would block every
later release of the family.

**Independent Test**: the first release after the rename publishes its
packages from the renamed repository's workflow with no token, and they
install.

**Acceptance Scenarios**:

1. **Given** the renamed repository, **When** its next release's tag is
   pushed, **Then** the publish workflow uploads the family's packages
   and they install from the index.
2. **Given** the index's record of who may publish the family's
   packages, **When** the rename is done, **Then** that record names the
   renamed repository before the next release is tagged.

---

### User Story 3 - Nothing else changes (Priority: P3)

An operator with a configuration that uses the AWS family installs it
and runs the system exactly as before the rename.

**Why this priority**: a repository's name is no part of what the family
does.

**Independent Test**: the family's acceptance tests and the reference
configuration's checks pass as before, with the same distribution,
import and entry-point names; one dispatched `live` run on the renamed
repository passes.

**Acceptance Scenarios**:

1. **Given** the rename, **When** the family is installed by its
   distribution names, **Then** it installs, loads and behaves as before.
2. **Given** this repository's CI, **When** it runs after the rename,
   **Then** it passes.
3. **Given** the renamed repository and the role's trust changed to
   follow it, **When** the `live` job is dispatched, **Then** it takes
   its read-only AWS role and its tests pass, creating nothing.
4. **Given** the role's trust after the change, **When** it is read,
   **Then** it admits the renamed repository and no longer admits the
   former name.

### Edge Cases

- A statement that records history (a past incident, a change log entry,
  a completed specification's records) names the repository as it was
  then: it keeps its words, and only a link that would otherwise break is
  pointed at the new address.
- A local checkout of the repository keeps working after the rename (its
  `origin` may name the old address, which redirects); the operator's own
  checkouts and the editor workspace that lists them are the operator's.
- The rename must not collide with an existing repository of that name
  (none exists on 2026-12-06).
- cs-image-system-3's specification 007 is still in progress and writes
  this repository's name into that repository; the rename's statements
  there are corrected after 007's phase 3 merges, or by 007 itself if it
  has not.
- Another repository's CI or release reads the family from the index by
  its distribution names, not by the repository: it is unaffected.
- The `live` job runs only when it is dispatched, so the rename breaks
  its sign-in to AWS with no check failing: the role's trust admits a
  repository by the subject of its token, and both forms of that
  subject carry the repository's name. Until the trust follows
  (FR-008) the job is refused the role at its "Federated AWS
  credentials" step, and nothing else in the repository is affected.
- GitHub's redirect does not carry the trust: a token is issued under
  the repository's current name. The former name's two subjects are
  removed, not kept beside the new ones, because a repository later
  made under the former name would be admitted by them.
- The role's trust is not this repository's to hold: it is declared in
  the reference configuration, whose bootstrap root maintains the
  role, so a trust changed by hand is put back by that root's next
  apply. The declaration changes there, through that repository's own
  branch and merge (FR-004), and the apply is the operator's.
- The repository secret `AWS_ROLE_ARN` stays with the repository
  through the rename (FR-001), and the role's ARN does not change: the
  secret needs no change.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The repository MUST be named
  `infrastructurebuilder/cs-image-system-aws-plugin`, with its history,
  branches, tags, issues, settings and secrets kept.
- **FR-002**: The old address MUST keep reaching the repository.
- **FR-003**: Every statement in this repository that names the
  repository (its README, documents, package manifests' links, release
  workflow, constitution) MUST name the new one, except statements that
  record history (Edge Cases).
- **FR-004**: Every statement in the system's other repositories
  (cs-image-system-3's documents, mechanism (`scripts/with-released-families`'s repositories), tests and reminders, including what its specification 007 writes; the reference configuration and the starters, where they name it) that names the family's repository MUST name the new one,
  except statements that record history; each repository's change goes
  through that repository's own branch and merge.
- **FR-005**: The index's record of who may publish the family's packages
  MUST name the renamed repository before the family's next release is
  tagged, and that release MUST publish with no upload token.
- **FR-006**: The family's distribution names (`cs-image-system-aws-runtime-plugin`, `cs-image-system-aws-tofu-ebs-instance-plugin`, `cs-image-system-aws-state-plugin`),
  import packages, entry points and namespaces MUST NOT change.
- **FR-007**: Each changed repository's acceptance tests MUST pass after
  its change.
- **FR-008**: The repository's `live` job MUST sign in to AWS after the
  rename. The read-only role's trust MUST admit the renamed repository,
  in both forms of its subject (the plain form and the id-bearing
  form), and MUST stop admitting the former name. The trust is declared
  in the reference configuration and applied from its bootstrap root:
  the declaration's change is that repository's (FR-004), and the apply
  is the operator's. This specification MUST say exactly what each is
  and that both are due right after the rename, before the `live` job
  is next dispatched, and its own work MUST change no access. One
  dispatched `live` run on the renamed repository MUST pass before this
  specification is done; that run reads AWS and creates nothing.

### Key Entities

- **The family's repository**: its address, the place its releases come
  from, the home the system's documents point to.
- **A statement naming it**: a link, a name in prose, a manifest's URL, a
  test's expectation, a release record.
- **The publishing record**: the index's list of repositories and
  workflows allowed to publish the family's packages.
- **The live check's access**: the trust of the read-only AWS role,
  which admits this repository's `live` job by the two forms of its
  subject, and the reference configuration's declaration of them; the
  apply that changes the trust is the operator's.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The repository answers at its new address, and the old
  address reaches it too.
- **SC-002**: A search of the system's repositories finds zero statements
  naming the old address as the family's current home (history records
  excepted).
- **SC-003**: The family's first release after the rename publishes all
  of its packages with no token, and they install.
- **SC-004**: The acceptance tests of every repository the rename
  changed pass, and the family's distribution and import names are the
  same before and after.
- **SC-005**: One dispatched `live` run on the renamed repository
  passes: it takes the read-only role under the new name and validates
  the fixture against AWS, creating nothing; and the role's trust, read
  back, names the renamed repository in both forms and the former name
  in neither.

## Assumptions

- "Rename repo" means the GitHub repository; the family's distributions
  and every name inside them stay as they are.
- The operator renames the repository on GitHub and updates the index's
  publishing record (both are the operator's actions on accounts this
  work does not act on); the work here prepares and corrects everything
  else, and says when each of the operator's steps is due.
- The local checkout's folder name (`cs-image-system-aws`) and the editor workspace
  are the operator's to rename; documents here name the
  repository, not anyone's folder.
- GitHub's redirect from the old name holds while no new repository takes
  the old name.
- The operator also applies the change to the read-only role's trust
  (FR-008), an action on an AWS account this work does not act on.
  That the trust names the repository by name in both forms of the
  subject, and where the trust is declared, are taken from this
  repository's README ("The `live` job and its AWS identity") and from
  cs-image-system-3's specification 007's record of T087. That a rename
  keeps the repository's numeric id, which the id-bearing form carries,
  is GitHub's behaviour and is not taken on trust: the plan reads the
  role's trust, the reference configuration's declaration and the
  repository's id before it says what each change is, and the id is
  read again after the rename.
- The family's 0.2.0 already on the index names the old address in its
  metadata; the redirect serves it, and no published release is changed.
- The repository's GitHub default branch (`develop`) and its other
  settings are unchanged by this specification.
