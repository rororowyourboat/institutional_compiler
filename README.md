# Institutional compiler

When a forecast changes, which approvals still stand?

This project turns a versioned decision model into checks, dependency traces and review requests. The first example follows a capital expansion decision into a hiring authorization while a separate financing decision remains valid.

## Run the compiler

Install [uv](https://docs.astral.sh/uv/) and use Python 3.12 or newer. The locked development environment includes [just](https://just.systems/). Run these commands from the repository root.

```sh
uv sync --locked
uv run --locked just demo
uv run --locked just test
```

With `just` on PATH, use `just setup`, `just demo`, `just packet` and `just test` directly. On first use the OpenSysML Python client downloads its matching verified service binary and starts it on a local socket. Allow the download and loopback access or provide a compatible local binary through `OPENSYSML_BINARY`.

## Model a decision

The [SysML v2 library](library/Institutional.sysml) defines Decision, Role, EvidenceSource, Assumption and Guard. The [library guide](docs/library.md) explains the relationships and walks through a second example for software releases.

```sh
uv run --locked just inspect
uv run --locked just inspect examples/release.sysml
```

These commands display the linked policy without requiring evidence or approvals. Existing standalone models need [migration](docs/modeling.md).

## What to expect

The [SysML v2 policy](examples/investment.sysml) defines three decisions. Treasury accepts borrowing rates up to 800 basis points. Expansion requires at least 15% demand growth and enough capacity. Hiring must fit the funded headcount and depend on a current expansion approval.

| Decision | [Forecast v3](examples/baseline.json) · 20% growth | [Forecast v4](examples/revised.json) · 5% growth |
| --- | --- | --- |
| Financing | CURRENT | CURRENT |
| Expansion | CURRENT | BLOCKED · DemandFloor fails |
| Hiring | CURRENT | WAITING · Expansion unresolved |

Only expansion needs immediate attention. Hiring's own headcount check still passes. The supplied approvals are fictional examples.

```sh
# Emit the comparison for a workflow integration
uv run --locked just packet

# Evaluate a snapshot with no prior approval records
uv run --locked python compiler.py examples/investment.sysml examples/baseline.json

# Check a new snapshot against existing approvals and report the changes
uv run --locked python compiler.py examples/investment.sysml examples/revised.json --previous examples/baseline.json --approvals examples/approvals.json --json
```

The compiler exits 0 when every decision is current, 1 for outstanding decisions and 2 for invalid input or compilation failure. Both direct commands above intentionally return 1. The demo and packet recipes check for the expected outstanding result so they can run as smoke tests.

## Read the design

- [Why a compiler layer?](docs/design.md) covers responsibilities, human judgment and limits.
- [Goals, features and constraints](docs/requirements.md) connects each requirement to a test and identifies production gaps.
- [Modeling contract](docs/modeling.md) explains the supported SysML subset, evidence, approvals and impact analysis.

## Design commitments

- Policy defines required evidence independently of the facts a proposal supplies.
- Missing information, violated conditions and outstanding judgment are separate outcomes.
- An approval applies to a specific decision and its dependencies. Changing an upstream input can invalidate downstream reliance.
- Every diagnostic should identify the check, evidence or decision that needs attention.
- The compiler produces a review record. Authority to act stays with the institution.

[Design notes and related research](https://github.com/rororowyourboat/research_patterns/tree/research/search-and-assurance)
