# Specifications

Work on the AWS family is specified here with Spec Kit, under the
[constitution](../.specify/memory/constitution.md). A specification
says what changes and why, for a named user, names the cs-image-system
[GOALS.md](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/GOALS.md)
requirement it advances (or says it advances none and why), and ends in
an acceptance that a command or a CI job can pass or fail. The family as
it arrived from cs-image-system-3 (specification 007 there), and as the
specifications there before it changed it (among them 016, which renamed
two of its packages), is not specified here; its golden and its tests describe
it.

Each specification is one directory: `spec.md` says what and why,
`plan.md` how, and `tasks.md` the steps, each ticked when it is done and
recorded with its evidence. A specification is **complete** only when
the constitution's definition of done holds (Development Workflow: every
task checked and recorded, `/speckit-converge` run after the last
implementation, its quickstart walked, its branch squash-merged, its
release published with every run it started green when its plan names
one, and its status line saying so); until then a merged one is
**merged**.

**Converged** is ✅ when the last `/speckit-converge` run on the
specification appended no task, and ❌ when it appended tasks or has
never been run. **Last converge check** is the date of that run, or
`never`. A ❌ whose appended tasks are all done still meets the
definition of done; the mark says only what the last run found.

| # | Spec | Converged | Serves | Ends in | State | Needs first | Branch | Tasks | Released in | Last converge check |
| ---: | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| 1 | [001 The AWS family's repository is named cs-image-system-aws-plugin](001-rename-repository/spec.md) | ❌ | a plugin author; operators and an adopting team; the operator who releases | the repository answering at its new address, no statement left naming the old one, its next release publishing with no token, and one dispatched `live` run passing under the new name | drafted, 2026-12-06 ([spec](001-rename-repository/spec.md)); amended the same day: the `live` job's access to AWS follows the rename (FR-008, SC-005) | cs-image-system-3's spec 007 phase 3 merged (it writes this repository's name there) | `feature/001-rename-repository` (not yet) | | | never |

## The order, and what stands beside the specifications

The rows are in the order the specifications were built, or are to be.
The repository adopted Spec Kit on 2026-12-05, when the family moved
here; before that, the family's work was specified in
[cs-image-system-3](https://github.com/infrastructurebuilder/cs-image-system-3)
(its specification 007, which brought the family here and released its
0.2.0 from this repository, and those before it). The family is one of
the system's plugins released from a repository of its own, beside the
Google Cloud family and the Okta plugin, whose repositories are being
renamed the same way.

## Working on a specification

`/speckit-specify`, then `/speckit-clarify` to settle open points,
`/speckit-plan`, `/speckit-tasks`, `/speckit-implement`, then
`/speckit-converge`. One feature branch per specification,
`feature/<name>` from `develop`.
