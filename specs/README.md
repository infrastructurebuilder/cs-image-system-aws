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
`never`.

| # | Spec | Converged | Serves | Ends in | State | Needs first | Branch | Tasks | Released in | Last converge check |
| ---: | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |

No specification has been written here yet. The repository adopted Spec
Kit on 2026-12-05, when the family moved here; before that, the family's
work was specified in cs-image-system-3 (its specification 007 and those
before it).

Working on a specification: `/speckit-specify`, `/speckit-clarify` to
settle open points, `/speckit-plan`, `/speckit-tasks`,
`/speckit-implement`, then `/speckit-converge`. One feature branch per
specification, `feature/<name>` from `develop`.
