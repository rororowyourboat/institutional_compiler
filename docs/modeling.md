# Modeling and compilation contract

[Design](design.md) · [Requirements](requirements.md) · [Source example](../examples/investment.sysml)

## 1. Write the decision model

Import the [institutional library](library.md) and use direct specializations. The CLI loads the package automatically. In another SysML tool include both the library and the model in the project.

```sysml
private import Institutional::*;
private import ScalarValues::*;

part def Treasury :> Role {
    attribute :>> label = "Treasury";
}

part def LoanTerms :> EvidenceSource {
    attribute :>> sourceId = "loan-terms";
    attribute borrowingRateBps : Integer;
}

part def Financing :> Decision {
    attribute :>> purpose = "Keep the credit facility available";
    ref part :>> owner : Treasury;
    constraint def RateLimit :> Guard {
        in borrowingRateBps : Integer;
        borrowingRateBps <= 800
    }
}
```

To migrate an earlier model, specialize each decision, redefine purpose, replace reviewer text with a typed owner, declare evidence fields and specialize each constraint. Earlier standalone definitions are rejected. Re-review the changed policy before relying on it.

Use unique role labels and source IDs. Declare each field once across the model. A field must have at least one consumer. Each decision needs an owner and at least one Assumption or Guard with named scalar inputs. Match inputs to fields by exact name and include units in names. Keep rules pure and use only their declared inputs. The compiler supports a restricted profile of SysML.

Add `ref part facility : Financing;` inside a dependent decision to require current financing. All such prerequisites are mandatory. Dependencies must form an acyclic graph.

## 2. Supply a snapshot

```json
{
  "borrowingRateBps": {"source": "loan-terms", "version": "2", "value": 650}
}
```

This supplies a borrowing rate of 650 basis points, or 6.5%. Source and version are nonempty text. The source must match the declared sourceId. Use one version per source across the snapshot. Integer values must be in the range −(2⁵³−1) to 2⁵³−1. Keep intermediate arithmetic within the engine's supported precision. A missing key differs from a zero value. An unknown key is rejected to catch spelling errors.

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

The basis is a SHA-256 fingerprint of the policy revision, decision ID, direct evidence records and prerequisite bases, serialized as deterministic JSON. The policy revision covers both the library and the entire model text. Source, version and value all count. A parent must have a matching approval on each run. Replacing its reviewer while retaining the same role and underlying basis does not change the child's basis.

The fingerprint identifies content. It provides no signature, authentication, expiration check or immutable audit history. The program treats all files as trusted operator inputs. A person with write access can fabricate a matching record. Do not use this CLI as a production authorization service.

## 5. Compare snapshots

Pass `--previous` to compare two sets of facts under the **same policy and approvals**. The compiler reports the prior computed status, changed observations and affected prerequisites. It cannot reconstruct historical sign-off without the original policy and approval records. Each JSON report includes the policy fingerprint, direct evidence, model rule IDs, outcomes, current basis if available and supplied approval record. Store it according to the institution's confidentiality policy.

## Profile boundaries

Use concrete specializations and single-valued inputs. Explicit collections, optional multiplicity, default evidence values and reference bodies that override behavior do not have corresponding runtime semantics here. The compiler rejects those shapes. Keep shared package names Institutional, Lifecycle, Organization and Assurance reserved for the compiler libraries.

A syntactically accepted constraint can still be unevaluable, for instance when it has inputs and no result expression. Its evaluation stays UNKNOWN. Successful static inspection only establishes that the declarations were linked. Evaluate representative scenarios before relying on a policy.

## Evidence types

The same types apply to decision inputs, advisory conventions, source observations and fulfillment receipts. Declare the type both on the source field and on every consuming constraint input. The linker rejects mismatches before a snapshot is evaluated.

| SysML scalar | JSON | Example | Common mistake |
| --- | --- | --- | --- |
| Integer | Safe integer | `650` | Sending `650.0` or `true` |
| Boolean | Literal true or false | `false` | Sending `0` or `"false"` |
| String | Nonempty text | `"SUP-42-r3"` | Treating identifiers as numbers |

A missing field yields UNKNOWN and has no default. Explicit false is an observation. String equality is exact. An institution that chooses to normalize identifiers should document and validate that normalization upstream. Set units explicitly for integer fields. Use separate sources or field names for quantities that have different meanings.

The [agreement example](../examples/agreement/policy.sysml) compares the registered revision with a submitted document ID. It also checks the reported Boolean signing status. The compiler can detect a signed copy of the wrong revision or the right revision without both signatures. It cannot inspect a contract, verify signatures, determine whether an amendment was omitted from the register or establish legal enforceability.

```sh
uv run ic test examples/agreement
uv run ic examples/agreement --as-of 2026-07-02 --explain RelyOnAgreement
```
