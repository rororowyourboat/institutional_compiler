default:
    @just --list

setup:
    uv sync --locked

# Compile a snapshot. Exit 1 means at least one decision is not current.
compile facts="examples/baseline.json" approvals="examples/approvals.json" model="examples/investment.sysml":
    uv run --locked python compiler.py {{quote(model)}} {{quote(facts)}} --approvals {{quote(approvals)}}

# A revised forecast should produce a review packet and exit 1.
demo:
    @just compile
    @result=0; uv run --locked python compiler.py examples/investment.sysml examples/revised.json --previous examples/baseline.json --approvals examples/approvals.json || result=$?; test "$result" -eq 1

# Machine-readable example with typed outcomes, evidence and changes.
packet:
    @result=0; uv run --locked python compiler.py examples/investment.sysml examples/revised.json --previous examples/baseline.json --approvals examples/approvals.json --json || result=$?; test "$result" -eq 1

test:
    uv run --locked python -m unittest discover -s tests -v

# Inspect linked roles, evidence contracts, checks and prerequisites without facts.
inspect model="examples/investment.sysml":
    uv run --locked python compiler.py {{quote(model)}} --inspect

# Replay the release example. A date can be supplied to examine prior decisions.
lifecycle date="2026-03-05":
    @result=0; uv run --locked python -m institutional examples/lifecycle/policy.sysml --history examples/lifecycle/history.json --as-of {{quote(date)}} || result=$?; test "$result" -le 1

# Check style and unsafe Python patterns without editing files.
lint:
    uv run --locked ruff check institutional compiler.py tests benchmarks scripts
    uv run --locked ruff format --check institutional compiler.py tests benchmarks scripts
    uv run --locked mypy institutional

# Build an installable wheel containing the SysML libraries.
wheel:
    uv build --wheel

# Follow the day-by-day changes in the release case.
timeline:
    @result=0; uv run --locked ic examples/lifecycle/policy.sysml --history examples/lifecycle/history.json --as-of 2026-03-07 --timeline || result=$?; test "$result" -eq 1

# Trace a waiting decision back to the failed check and the role that can act.
why name="Hiring":
    @result=0; uv run --locked ic examples/investment.sysml examples/revised.json --approvals examples/approvals.json --explain {{quote(name)}} || result=$?; test "$result" -eq 1

# Show two individually feasible plans that overbook one shared team.
staffing:
    @result=0; uv run --locked ic examples/staffing/policy.sysml --history examples/staffing/history.json --as-of 2026-04-02 || result=$?; test "$result" -eq 1

# Observe a one-day exception and the following day's loss of authorization.
procurement:
    @result=0; uv run --locked ic examples/procurement/policy.sysml --history examples/procurement/history.json --as-of 2026-05-02 --timeline || result=$?; test "$result" -eq 1

# Check which decisions could rely on the changed forecast, without supplying a snapshot.
impact target="source:demand-forecast":
    uv run --locked ic examples/investment.sysml --impact {{quote(target)}}

# Compare an overdue obligation with the outcome on the next day.
changes:
    uv run --locked ic examples/lifecycle/policy.sysml --history examples/lifecycle/history.json --since 2026-03-04 --as-of 2026-03-05

# Compare a non-blocking team convention with loss of authority after a transfer.
teams:
    uv run --locked ic examples/teams --as-of 2026-05-01
    @result=0; uv run --locked ic examples/teams --as-of 2026-05-02 --timeline || result=$?; test "$result" -eq 1

# Synthetic replay scaling with an in-memory evaluator, excluding OpenSysML startup.
benchmark:
    uv run --locked python -m benchmarks.replay

# Run policy owner acceptance cases, including expected refusals.
cases $options="":
    @for project in teams lifecycle procurement staffing delivery corroboration agreement; do \
        uv run --locked ic test "examples/$project" $options || exit 1; \
    done

# Group two blocked teams into a single action for their shared capacity constraint.
queue:
    @result=0; uv run --locked ic examples/staffing --as-of 2026-04-02 --queue || result=$?; test "$result" -eq 1

# Compare incidental outcomes with explicit rule assertions in every example.
coverage:
    @just cases --coverage

# Check every combination of pass, deviation or missing evidence in the Payments fixture.
matrix:
    uv run --locked python -m benchmarks.team_matrix

# Follow an invoice that depends on proof of delivery for a particular order revision.
delivery:
    @result=0; uv run --locked ic examples/delivery --as-of 2026-06-06 --timeline || result=$?; test "$result" -eq 1

# Verify the wheel in a temporary environment outside repository imports.
smoke:
    uv run --locked python scripts/smoke_wheel.py

# Run all release checks with the locked dependencies.
verify: lint test cases matrix smoke

# Produce a Markdown review guide without reading a case history.
handbook project="examples/teams":
    uv run --locked ic {{quote(project)}} --handbook

# Cross-check time, delegated votes, objections, evidence changes and task creation.
governance:
    uv run --locked python -m benchmarks.governance_matrix

# Show the effect of unreported, shared and disjoint origins.
corroboration:
    @result=0; uv run --locked ic examples/corroboration --as-of 2026-02-07 --timeline || result=$?; test "$result" -eq 1

# Recompile the seven fictional histories for the static decision explorer.
site-data:
    uv run --locked python -m scripts.build_explorer

# Serve the checked-in explorer, without starting OpenSysML.
site:
    python3 -m http.server 3000 --bind 127.0.0.1 --directory site
