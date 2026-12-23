# How to verify a change

Run the complete release check from a clean checkout.

```sh
uv sync --locked
uv run --locked just verify
```

The first run needs access to package downloads, the OpenSysML service binary and a loopback socket. If you set `OPENSYSML_BINARY`, use an absolute path. The wheel smoke test deliberately changes directories. The lockfile fixes Python package versions. The service is managed separately by OpenSysML.

| Recipe | Question | Failure means |
| --- | --- | --- |
| lint | Are the compiler modules consistent with the pinned formatter, linter and type checker? | Fix the reported source issue. The type checker includes unannotated function bodies |
| test | Do adapter, linker, replay, queue, integration and invalid-input tests still hold? | Inspect the named regression before updating any fixture |
| cases | Do the checked-in institutional examples meet their owner-written expectations? | A policy behavior or expected outcome changed |
| matrix | Do the Payments predicates agree with a finite independent oracle? | Investigate expression semantics, missing values or predicate polarity |
| smoke | Does a newly built wheel run in a clean environment without the checkout on its import path? | Check packaging, missing libraries, entry points and archive behavior |

The smoke test creates a temporary environment, installs only locked runtime dependencies and the built wheel, initializes an expense project, runs examples and verifies an archive across separate processes. It writes no approval to a user project.

## When an approval fixture fails

1. Read the failing scenario and identify the earliest approval with a mismatched basis.
2. Compare the old policy text, library version, direct evidence, prerequisite bases and any completion receipts.
3. Decide whether the behavior change is intentional. If it is, review the hypothetical case again and update only the affected fictional examples. Keep the test's original safety property explicit.
4. Never rewrite a real vote to satisfy a changed model. Retain its original review packet and reconcile open commitments under the institution's change procedure.

## What this suite cannot show

These are synthetic cases. They do not establish policy completeness, authentic data, legitimate grants, reviewer competence or field reliability. Before use, select historical cases independently of the model author. Include missing documents, amended terms, ordinary approvals, disputed authority and genuine exceptions. Have human reviewers classify expected actions before seeing compiler output. Measure missed blockers, unnecessary escalations, elapsed review time and unresolved work by role. Keep downstream action disabled during that evaluation.

## Calendar and governance cross-check

Run `uv run just governance` for a longer finite check. The synthetic fixture uses a constant in-memory evaluator and a two-seat council. It varies vote lifetime, freshness, duty length, delegate and objection expiry, membership loss, revocation, withdrawal and evidence changes. It compares 5,760 histories across eight cutoffs with a separate calculation of the first and last possible authorization dates.

A case where quorum exists briefly is especially revealing. If an objection expires at the start of a day and a reviewer leaves later that day, the duty may already have opened. End-of-day status alone cannot recover that fact. The oracle checks both decision and outstanding task status and verifies that the work queue never silently drops all outstanding work. These 46,080 projections cover this finite model and ordering convention. They do not test authenticated event ingestion or production traffic.
