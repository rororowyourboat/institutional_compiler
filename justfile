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
