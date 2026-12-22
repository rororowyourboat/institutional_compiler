# The compiler layer

## What problem are we solving?

A team approved an expansion using forecast v3. An analyst publishes v4. Both spreadsheets calculate correctly. Does the hiring team still have a defensible basis for opening positions?

Answering requires the previous decision, its evidence, the agreement that made the evidence relevant, and the authority responsible for reconsideration. Producing more recommendations does little to recover that context. We want the reviewer to see **which obligation changed, what it affects and what remains unresolved**.

## Three responsibilities

1. **Translate** a shared institutional model into an executable set of checks and a review packet. Every emitted condition should point back to its model element.
2. **Verify** evidence against those conditions. Distinguish missing evidence from a violated rule and from an outstanding human decision.
3. **Propagate changes** along declared dependencies. Never silently carry a prior approval to a materially different basis.

The governing institution defines what constitutes a material change. This prototype uses exact evidence identity and content. A changed source revision requires fresh review even if its value remains within bounds.

## Separation of responsibilities

| Participant | Contribution | Limit |
| --- | --- | --- |
| Policy owner | Specifies decisions, evidence inputs, roles and thresholds | Must validate the model against actual practice |
| Analyst or AI assistant | Proposes a design and gathers records | Cannot define away required evidence by omitting it |
| OpenSysML | Resolves SysML v2 symbols and evaluates constraints on supplied inputs | A passing evaluation covers these values only |
| Institutional compiler | Resolves dependencies, compares evidence with the model and checks approval records | Cannot establish the truth of an input or authenticate a person |
| Authorized reviewer | Resolves ambiguity and accepts or declines residual risk | Needs time, context and a way to block release |

A human can approve a policy and delegate bounded routine checks. Which decisions require individual sign-off is itself a policy choice. The first implementation requires an approval record for each decision.

## Constraints and non-goals

- Keep the model and evidence separate. A contract register controlled by the same planner that selected the documents may duplicate its omissions. Use independent inventories where completeness matters.
- Expose the difference between a declared obligation and an adequate one. A correct proof of the wrong theorem and a passing check on an incomplete agreement have the same limitation.
- Preserve older decisions as history. A new report assesses current reliance. It does not erase the fact that an approval once existed.
- Minimize context overload. Identify the first failing obligation and show the chain of consequences. Avoid assigning downstream reviewers a local fix for an upstream issue.
- Keep analysis separate from execution. This tool never sends a notice, transfers funds or opens a position. An institution must supply authenticated records and enforce action permissions elsewhere.

## How we will judge usefulness

Pilot in shadow mode on past changes with known consequences. Compare the compiler queue to independent reviewer judgments. Count missed dependencies, unnecessary reviews, unresolved evidence, time to reconstruct a decision and total reviewer minutes. Track queue age as proposal volume grows. Reject a rollout that saves drafting time while missing required reviews or exceeding reviewer capacity.

[Research context](https://github.com/rororowyourboat/research_patterns/blob/research/search-and-assurance/connections/unified-v3.md) · [Operational risks](https://github.com/rororowyourboat/research_patterns/blob/research/search-and-assurance/adopting-ai.md)
