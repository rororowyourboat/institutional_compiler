# Goals, features and acceptance criteria

[Design rationale](design.md) · [Modeling contract](modeling.md) · [Run the example](../README.md)

## Use case

An analyst revises a forecast. Treasury, investment reviewers and hiring staff need to know which commitments they can still rely on. The first compiler should turn one policy and a set of versioned observations into a reproducible, inspectable answer. Success means a reviewer can identify the changed input, locate the governing rule, understand the consequence and determine who should act next.

## Engineering requirements for the first release

| ID | Required feature | Acceptance example | Evidence |
| --- | --- | --- | --- |
| IC-01 | Use SysML v2 as the source of numeric rules | Changing the demand floor in the model changes the verdict without editing Python | `test_threshold_uses_model` |
| IC-02 | Resolve typed evidence independently of supplied values | Omitted capacity is unknown. A Boolean in an integer field is invalid | `test_missing`, `test_invalid_scalar` |
| IC-03 | Reject ambiguous or unsupported inputs | Duplicate keys, undeclared facts, invalid syntax and unsupported parameter types stop compilation | `test_duplicate_key`, `test_unexpected_input`, `test_invalid_sysml`, `test_unsupported_type` |
| IC-04 | Build an explicit reliance graph | Cycles are rejected. The example orders financing before expansion before hiring | `test_cycle`, `test_baseline` |
| IC-05 | Separate evaluation from authorization | A passing rule without an approval still requires review. An incorrect role cannot satisfy the approval | `test_no_approval`, `test_wrong_role` |
| IC-06 | Bind reliance to the reviewed basis | A new revision with the same value requires review. Re-approval upstream leaves the old downstream record stale | `test_stale_approval_even_on_pass_and_downstream_reapproval` |
| IC-07 | Propagate changes and route work | A demand drop affects expansion and hiring. Treasury stays current. Only expansion enters the attention list | `test_impact` |
| IC-08 | Generate human and machine outputs from the same decisions | The Markdown and JSON show the same rule, evidence version, review role and dependency path | `test_status_and_output_contract`, `test_invalid_input_has_no_packet` |

Tests live in [test_compiler.py](../tests/test_compiler.py). The outputs support reviewers and workflow integrations. There is no automatic execution of institutional actions.

## Lifecycle and organizational acceptance criteria

| ID | Behavior | Regression coverage |
| --- | --- | --- |
| IC-09 | Missing or stale inputs cannot satisfy a positive or negative predicate | [Replay tests](../tests/test_history.py) |
| IC-10 | Distinct dated votes, revocation, withdrawal and objections govern quorum | [Authority and calendar cases](../tests/test_history.py) |
| IC-11 | Approval and fulfillment have separate state and supporting evidence | [Obligation cases](../tests/test_history.py) |
| IC-12 | A shared limit detects joint overcommitment | [Staffing tests](../tests/test_pools.py) |
| IC-13 | Exceptions require independent, current authority and preserve failed predicates | [Permit tests](../tests/test_permits.py) |
| IC-14 | Parent team rules bind, advisory conventions remain nonblocking and transfers affect votes | [Team tests](../tests/test_teams.py) |
| IC-15 | Operators can inspect, explain and compare decisions | [Analysis](../tests/test_analysis.py) and [explanation](../tests/test_explain.py) |
| IC-16 | An alternate adapter and a clean starter project use the same runtime | [Frontend](../tests/test_frontend.py) and [project tests](../tests/test_project.py) |

## Constraints on the original snapshot profile

- **Finite scope.** The first profile accepts a single trusted model, a directed acyclic graph and integer observations. Use named units such as basis points. Semantic unit conversion, and probabilities are outside this profile. Dated votes and exceptions use the [lifecycle profile](lifecycle.md).
- **One decision, one authority role.** An upstream decision must be current for a downstream decision to rely on it. Joint approvals, delegated authority, quorum and time-limited exceptions are outside this profile.
- **Explicit dependencies.** A team must declare every required input. The compiler cannot discover a forgotten supplier obligation or infer that a document is authoritative.
- **No silent default.** A missing observation prevents that rule from passing. An engine or model failure must stop the command or produce an unresolved check. Consumers must verify process exit status before using the report.
- **Conservative invalidation.** Evidence changes affect only declared consumers and descendants. Any edit to the SysML source invalidates all bases, including formatting changes. The prototype recomputes the graph on each run. Selective invalidation of approvals is separate from incremental execution.
- **Review bandwidth.** Waiting dependents stay visible without creating redundant action requests. A failing downstream rule can still require separate attention in its own right.

## Before operational use

| Remaining capability | Failure it must prevent | Proposed test |
| --- | --- | --- |
| Trusted evidence inventory, freshness and revocation | Current-looking values from the wrong document or a superseded version | Remove a required source class and replay a revoked record |
| Authenticated identity and decisions | A person self-assigns an authority role in JSON | Attempt an approval without entitlement and verify rejection |
| Versioned decision history | A later edit obscures what reviewers originally saw | Reconstruct an earlier approval after policy and source changes |
| Explicit exception handling | Review pressure turns an unresolved condition into a silent override | Exercise rejection, escalation, named override and expiry |
| Validated model coverage | The system satisfies every modeled rule while missing a real obligation | Independently derive requirements from actual cases and challenge omissions |
| Capacity and outcome monitoring | The system improves draft volume while increasing unsafe acceptance or queues | Run a shadow pilot and compare errors, elapsed time and reviewer minutes |

An LLM integration can propose inputs or explain a diagnostic later. Keep the authoritative model, approval service and enforcement boundary outside the proposal generator's control.
