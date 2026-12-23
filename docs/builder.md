# Institution builder

Start the [local site](../README.md#build-your-own-institution) and select **Builder**. Run the site with the Python server so the diagram can be compiled with OpenSysML.

## Build a two-stage decision

1. Name your institution. Add a **Team** called Engineering and a **Role** called Release lead. Select the role and check the team assignment.
2. Add **Evidence** called Passing tests and enter 9. Add a **Decision** called Deploy and select Release lead as its owner.
3. Add a **Rule** called Test floor. Choose Deploy, Passing tests, Require condition, `>=` and 10. The deployment is blocked. Select the alert to return to the rule.
4. Add evidence for Release notes ready and enter 1. Add a decision called Announce and attach a rule requiring that evidence to equal 1.
5. Select Deploy, press **Connect**, then select Announce. Announce waits for Deploy despite its own passing check. The inspector also lets you select several required decisions.
6. Select **Set baseline**. Change Passing tests to 10. Both decisions become current with simulated votes. Try clearing the evidence or unchecking the staffed role. Compare the statuses and alerts. Select **Restore baseline** to revert.

The editor suggests links based on your current selection and the most recently created nodes. Check each link in the inspector. Drag cards to move them. **Arrange** clears manual positions. **Fit** adjusts the zoom. **Decisions only** hides the organization and evidence while retaining decision prerequisites.

## What links mean

| Start | End | Meaning |
| --- | --- | --- |
| Team | Team | Parent to child. A child has at most one parent and inherits its rules |
| Team | Role | The role belongs to that team |
| Role | Decision | The role owns approval of that decision |
| Evidence | Rule | The comparison reads this observation |
| Rule | Team or decision | Applies throughout that team hierarchy or to that one decision |
| Decision | Decision | The first must be current before the second can be approved |

Connecting a single-valued field replaces its prior link. Decisions can have many prerequisites. Deselect a prerequisite to remove it. Deleting a node removes its links. Undo restores the prior draft.

## Read the diagnostics

- **Error** means the structure needs repair. Missing owners, orphaned rules, invalid thresholds and dependency or reporting cycles prevent compilation. The editor clears prior verdicts while it checks a draft.
- **Blocker** indicates a failed requirement, a true prohibition or unresolved binding evidence. A missing observation gives UNKNOWN. A violated check gives BLOCKED.
- **Warning** includes advice, unused inputs and outstanding review work. Recommendations cannot authorize or veto a decision. Every decision needs at least one binding local or inherited rule.
- **Waiting** lists unresolved prerequisites. Select a decision to inspect its effective checks or follow downstream links.

A baseline compares decision statuses by stable node ID. Equal statuses do not guarantee equal evidence, rules or authority. Each run creates fresh simulated approvals in dependency order. One fictional holder occupies each staffed role. Each eligible decision needs one vote. Disable simulated approval to model a reviewer withholding that vote.

## Save and replay

The latest draft is saved in local storage for this browser and site. The baseline and undo stack last for the current page session. Export a JSON draft before switching browsers or clearing site data. Import a builder JSON file to resume editing. Drafts are sent to the private Python service for validation. Use fictional or de-identified records.

Expand **Generated SysML and synthetic history** and download both files to the same empty directory, for example `my-case`. From the repository root run

```sh
uv run ic my-case --as-of 2026-06-01
```

The generated source uses stable node IDs such as `n5`. The expanded view shows the corresponding display names. Keep the JSON draft to preserve labels, visual layout and unused nodes. Editing the original model can invalidate the exported votes. Download a matching pair after changes.

The builder accepts up to 80 nodes, whole-number inputs and thresholds from −1,000,000 to 1,000,000 and one evidence comparison per rule. Combine rules by assigning multiple checks to a decision or team. The compiler also supports more advanced models such as dated obligations and delegated quorums. Those still require authoring SysML and event records outside this editor.
