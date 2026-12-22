# What can we reconstruct?

The decision packet answers what the compiler could establish at a particular cutoff. A timeline shows the sequence of approvals, objections, deadlines and evidence changes. A local archive preserves the exact inputs behind one packet even when the project directory changes.

## Keep a local review

Run these commands in a trusted environment. Choose a new filename in a protected location. The archive contains sensitive material, including policy text, evidence, identities, explanations and review history. Shell redirection overwrites an existing file.

```sh
uv run ic archive examples/lifecycle --as-of 2026-03-04 > release-review.json
uv run ic verify release-review.json
```

The archive includes the combined policy source, all three library texts, compiler and OpenSysML package versions, Python version, history through the inclusive cutoff and the resulting packet. Module filenames and future entries are excluded. The content ID fingerprints the serialized review in deterministic key order. Keep the installed wheel and environment lock alongside an important archive.

Verification first checks the content identifier, cutoff, library text and package versions. It recompiles the recorded policy with the installed runtime and compares each packet section. It reports version information and the sections that differ. The recorded Python version is shown for diagnosis. Use trusted projects and archives only. No archived Python code is executed.

An archive export returns 0 when it succeeds. Verification returns 0 for an identical packet, 1 for a reproducible run with differing results and 2 for an invalid or incompatible archive. A successful reproduction of a blocked decision is still a blocked decision. The verification output includes the replayed attention list.

## What counts as institutional memory?

- `--timeline` shows the order of changes that led to a decision.
- `--since` compares two cutoffs under one policy. A temporary intermediate lapse may not show up in the endpoint comparison.
- `--departures` surfaces reasons recorded for comply-or-explain decisions. An earlier case can inform judgment without automatically authorizing a new one.
- `ic archive` preserves a review at a policy boundary. Compare the original and amended packets with `institutional.compare`. The result flags a different policy revision. It does not attribute causal effects.

## Limits

A content identifier detects accidental changes when checked against a trusted copy. An editor who controls both records and identifiers can fabricate a consistent archive. Reproduction only establishes agreement with the recorded data and policy. For assurance, independently retain signed records, verify the issuer, protect access, keep an immutable external log and enforce an approved retention schedule.

The CLI does not migrate live approvals or open commitments across policy revisions. Archive the old record before a change, reconcile each outstanding duty and obtain the appropriate authority for the new basis. A new history file alone cannot discharge old obligations.
