default:
    @just --list

setup:
    uv sync --locked

compile facts="examples/baseline.json" approvals="examples/approvals.json" model="examples/investment.sysml":
    uv run --locked python compiler.py "{{model}}" "{{facts}}" --approvals "{{approvals}}"

demo:
    @just compile
    @just compile examples/revised.json || test $? -eq 1

test:
    uv run --locked python -m unittest discover -s tests -v
