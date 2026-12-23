# Modeling and compilation contract

[Design](design.md) · [Requirements](requirements.md) · [Source example](../examples/investment.sysml)

## 1. Write the decision model

Use one top-level SysML v2 part definition per decision. The following pattern is drawn from the executable example.

```sysml
private import ScalarValues::*;

part def Financing {
    attribute purpose : String = "Keep the credit facility available";
    attribute reviewer : String = "Treasury";
    constraint def RateLimit {
        in borrowingRateBps : Integer;
        borrowingRateBps <= 800
    }
}
```

A dependent part declares `ref part facility : Financing;`. A reference means “this decision relies on the referenced decision being current.” This is a convention of this compiler profile. SysML by itself does not impose that approval policy.

Use only standalone part definitions with these two string attributes, typed part references and one or more named constraint definitions. Each constraint accepts one or more named Integer inputs. Every constraint is required. Same-named inputs refer to the same fact across the model. Use unique names for different observations and declare units in those names. Keep rules pure and express them in terms of their declared inputs. The adapter is not a general SysML conformance checker.

## 2. Supply a snapshot

```json
{
  "borrowingRateBps": {"source": "loan-terms", "version": "2", "value": 650}
}
```

This supplies a borrowing rate of 650 basis points, or 6.5%. Source and version are nonempty text. Values must be integers in the range −(2⁵³−1) to 2⁵³−1. Keep intermediate arithmetic within the engine's supported precision. A missing key differs from a zero value. An unknown key is rejected to catch spelling errors.

OpenSysML parses and resolves the model. The Python adapter extracts part and constraint symbols, parameter types and references into a graph. For each complete input set it calls `verify_constraint` with named arguments and the run engine. This evaluates a particular assignment. It does not prove a universal theorem.

## 3. Interpret results

The first applicable line determines the decision status. Every local check still appears in the report.

| State | Condition | Next step |
| --- | --- | --- |
| BLOCKED | At least one local rule failed | Resolve the violated requirement with its owner |
| UNKNOWN | A local rule lacks evidence or a conclusive result | Obtain evidence or investigate the evaluation |
| WAITING | Local checks pass but a prerequisite is unresolved | Follow the dependency first |
| REVIEW | All prerequisites and local checks pass but no matching approval exists | Request a decision from the named role |
| CURRENT | The record matches the role and current basis | Rely only within the modeled scope |

The attention list includes BLOCKED, UNKNOWN and REVIEW. WAITING points to the immediate prerequisites instead. A model, transport or input error that prevents compilation exits with code 2 and no usable packet.

## 4. Supply an approval record

Start with no approvals by omitting `--approvals`. The first eligible decisions include a `basis` identifier. The reviewer examines the evidence, assumptions and intended action. After an actual approval, the integration records that identifier under the decision name with a reviewer and role. Compile again to expose the next eligible decisions. See [fictional records](../examples/approvals.json). Never auto-approve a newly computed basis.

The basis is a SHA-256 fingerprint of the policy revision, decision ID, direct evidence records and prerequisite bases, serialized as deterministic JSON. The policy revision covers the entire model text. Source, version and value all count. A parent must have a matching approval on each run. Replacing its reviewer while retaining the same role and underlying basis does not change the child's basis.

The fingerprint identifies content. It provides no signature, authentication, expiration check or immutable audit history. The program treats all files as trusted operator inputs. A person with write access can fabricate a matching record. Do not use this CLI as a production authorization service.

## 5. Compare snapshots

Pass `--previous` to compare two sets of facts under the **same policy and approvals**. The compiler reports the prior computed status, changed observations and affected prerequisites. It cannot reconstruct historical sign-off without the original policy and approval records. Each JSON report includes the policy fingerprint, direct evidence, model rule IDs, outcomes, current basis if available and supplied approval record. Store it according to the institution's confidentiality policy.
