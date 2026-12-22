# Institutional compiler

When a forecast changes, which approvals still stand?

This project turns a versioned decision model into checks, dependency traces and review requests. The first example follows a capital expansion decision into a hiring authorization while a separate financing decision remains valid.

## Design commitments

- Policy defines required evidence independently of the facts a proposal supplies.
- Missing information, violated conditions and outstanding judgment are separate outcomes.
- An approval applies to a specific decision and its dependencies. Changing an upstream input can invalidate downstream reliance.
- Every diagnostic should identify the check, evidence or decision that needs attention.
- The compiler produces a review record. Authority to act stays with the institution.

[Design notes and related research](https://github.com/rororowyourboat/research_patterns/tree/research/search-and-assurance)
