# Institutional compiler

**Which decisions can we still rely on, who can change them, and what work remains due?**

This compiler turns SysML v2 policies and versioned records into review packets. It can trace a hiring delay to a forecast, identify a staffing conflict, explain a lost approval after a team transfer, or show a missed obligation even while authorization remains current.

It runs locally through OpenSysML. No AI service is required. Treat the inputs as trusted operator records. The prototype cannot authenticate people, prove that a source is complete or execute an institutional action.

## Build your own institution

Run `uv sync --locked` and `uv run just site`, then open the [institution builder](http://localhost:3000/#builder). Start with an empty canvas or choose **Example**. Set a baseline and change demand growth from 12 to 18 to see expansion and hiring become eligible for simulated approval.

The [builder walkthrough](docs/builder.md) covers connecting nodes, inherited rules, alerts, local drafts and replaying the exported model.

## Change a policy and follow its effects

Run `uv sync --locked` and `uv run just site`. Open the [live sandbox](http://localhost:3000/#sandbox). The sandbox uses a separate fictional purchasing model. The seven recorded scenarios in the Explorer remain read-only.

1. Under **Evidence**, clear the supplier rating. The compiler reports missing evidence. Enter 50 and the supplier fails the minimum rating. The order waits, no delivery duty opens and payment waits.
2. Reset, then set peer reviews to zero. Under **Rules**, switch the Controls rule from a mandatory guard to an advisory convention. Compare the warning with the earlier block.
3. Under **Teams**, move Lee to Finance while leaving the buyer role in Purchasing. The order now lacks an eligible vote. Change the role's team and inspect the inherited checks as well as authority.
4. Use **Set baseline** to keep a result for comparison. **Undo edits** restores that baseline. **Reset all** restores the original example. Changes live in this browser tab until reload.

The [local server](sandbox/server.py) accepts only the controls listed in [the model builder](sandbox/model.py). It generates SysML v2 from a bounded [template](sandbox/order.sysml.in) and replays a fresh hypothetical history through June 4. Each eligible fictional reviewer can cast a new simulated vote on the current basis. Choose **Withhold all votes** to see where human judgment is required. A policy edit changes the revision across all decisions even when their outcomes stay the same. Expand the output below the flow to inspect the generated model and review packet.

The sandbox runs locally with OpenSysML. It has no authentication or persistent record store. Keep it on a trusted computer or private preview and use fictional values. Serving only the static files supports the Explorer and field guide. Live edits require the Python service.

## Read the SysML v2 source

Open the [SysML v2 page](http://localhost:3000/#sysml) or choose **View SysML v2** in Builder, Sandbox or Explorer. Switch models with the picker. Search the outline by declaration or builder display name, then select a result to jump to its line. Copy and Download preserve the policy text without the display labels or line numbers. The view is read-only. Edit the model in Builder or Sandbox and reopen the page to see the updated text.

## Explore visually

Open [site/index.html](site/index.html) from a local checkout or run `uv run just site` and visit [localhost:3000](http://localhost:3000). The site includes seven fictional scenarios. No API, credentials or live compiler process are needed to browse.

Start with **Order to payment**. Select **Check delivery** on June 2 to inspect the partial receipt. Step to June 4 to see payment approved, then June 6 to see why the old receipt belongs to the earlier order. Use **Scenarios** to switch cases and **Field guide** to explore the six layers.

To update the site after changing a fixture, run `uv run just site-data` and commit the regenerated `site/examples.js`. This replays the cutoffs in [the exporter](scripts/build_explorer.py) with OpenSysML. The dates and captions are curated. Browser assets include the underlying records, so keep these fixtures fictional. Serve only the `site/` directory for a static deployment.

## Get started

Install [uv](https://docs.astral.sh/uv/) and use Python 3.12 or newer. From the repository root run these commands.

```sh
uv sync --locked
uv run just teams
uv run just timeline
uv run just delivery
uv run just why Hiring
uv run just queue
```

On first use OpenSysML downloads its matching verified service binary and starts a local socket. Allow the download and loopback access or provide a compatible binary with `OPENSYSML_BINARY`. The locked development environment includes [just](https://just.systems/). Run `uv run just` to list recipes.

[Run a first pilot](docs/pilot.md) with a supplier agreement. Walk through four cases and measure missing controls, review time and backlog before enabling a workflow.

## Start your own project

```sh
uv run ic init my-team
uv run ic test my-team
uv run ic my-team --inspect
uv run ic my-team --handbook
uv run ic my-team --schema history
uv run ic my-team --as-of 2026-01-01 --explain Spend
```

The starter has one budget rule and sample observations. The last command intentionally exits 1. An eligible expense still needs review. Edit `my-team/policy.sysml` and `my-team/history.json` to model your case. For separate team, evidence and decision files see the [modular example](examples/teams/institution.toml).

The [agreement example](examples/agreement/policy.sysml) uses text identifiers and a Boolean signing flag to distinguish missing, superseded and unsigned documents. Run `uv run ic test examples/agreement`.

## Explore the six layers

| Layer | What the compiler checks | Run with `uv run just` |
| --- | --- | --- |
| Evidence and claims | Do two reports share an origin? Which decisions rely on a forecast? | `corroboration`, `impact`, `why Hiring` |
| Teams and authority | Which rules apply, and whose vote still counts? | `teams` |
| Obligations and exceptions | Can an emergency exception waive this guard? When does it expire? | `procurement` |
| Operations | Can two otherwise feasible plans fit one team’s capacity? | `staffing` |
| Time | Is an approved rollout overdue for verification? | `lifecycle 2026-03-04` |
| Institutional memory | What changed between two dates? Which actions and deadlines explain it? | `timeline`, `changes` |

## Choose a workflow

Write [executable examples](docs/scenarios.md) in JSON to test the decisions your team cares about.

- **Snapshot** uses a policy, current facts and optional approval records. [Modeling contract](docs/modeling.md)
- **Lifecycle** replays dated evidence, grants, decisions, assignments and completion records. [Event reference](docs/lifecycle.md)
- **Team policies** add inherited obligations on decisions, membership checks and advisory conventions. [Teams and conventions](docs/teams.md)

Use [a policy trial](docs/teams.md#try-a-rule-change-before-adopting-it) to see what would change if a team made its Friday review convention mandatory.

The direct CLI returns 0 for a successful static query or a review packet without pending work, 1 for outstanding work and 2 for invalid input or compilation failure. A filtered view such as `--explain` still returns the status of the whole packet. Example recipes handle expected nonzero outcomes. Use `--json` for integration.

```sh
uv run ic examples/teams --impact team:Engineering
uv run ic examples/lifecycle --as-of 2026-03-05 --since 2026-03-04
uv run ic examples/lifecycle --as-of 2026-03-05 --json
```

## A snapshot example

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

Both direct commands above intentionally return 1.

See the [review packet contract](docs/integration.md) for programmatic use, exit codes and integration safeguards.

See [institutional memory](docs/memory.md) to archive and reproduce a decision at a specific cutoff.

## Develop and extend

Run `uv run --locked just verify` for the [complete verification sequence](docs/verification.md). Individual checks are available below.

```sh
uv run just lint
uv run just cases
uv run just coverage
uv run just test
uv run just benchmark
uv run just wheel
```

See the [architecture guide](docs/architecture.md) for the Python API, compiler passes, extension points and trust boundaries. The [library guide](docs/library.md) introduces the reusable SysML v2 primitives.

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
