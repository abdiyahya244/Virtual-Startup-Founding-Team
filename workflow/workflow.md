# Workflow

## Starting Agent
The workflow starts with the CEO Agent because the CEO creates the first business strategy and coordinates the team.

## Available Agents
- CEO: strategy, coordination, final business plan
- CTO: MVP architecture and technical feasibility
- CFO: financial feasibility and cost critique
- CMO: target market, positioning, acquisition, and pricing direction

## Shared State
The shared state is implemented in `state.py`. It stores the startup idea, each agent's plan, feedback history, routing history, decisions, current agent, revision count, max revisions, status, and final business plan.

## Routing
Agents choose `route_to` in their JSON output. Python validates that the destination is one of:

`CEO`, `CTO`, `CFO`, `CMO`, or `FINAL`.

Python does not decide business reasoning with budget thresholds or fixed if-else business rules. The LLM agent decides whether to approve, revise, continue, or finalize.

## Feedback Loops
Feedback loops happen when an agent returns:

```json
{
  "decision": "revise",
  "route_to": "CTO"
}
```

The feedback is stored in shared state. The routed agent receives the updated state, including the critique, and revises its previous work.

## Revision Examples
- CFO can route back to CTO if the technology plan is too expensive.
- CMO can route back to CEO if the target audience or positioning is unclear.
- CFO can route back to CEO if the business model is financially weak.
- CMO can route to CTO if the product features do not support the market promise.

## Termination
The workflow ends when an agent returns:

```json
{
  "decision": "finalize",
  "route_to": "FINAL"
}
```

In normal operation, the CEO should produce the final business plan.

## Max Revisions
`max_revisions` prevents infinite loops. If the revision count reaches the limit, the orchestrator routes to CEO and asks for the best possible final plan with unresolved risks listed.

## Mermaid Diagram

```mermaid
flowchart TD
    User["User enters startup idea"] --> CEO["CEO strategy"]
    CEO -->|"needs technical plan"| CTO["CTO technology plan"]
    CEO -->|"needs market review"| CMO["CMO market plan"]
    CEO -->|"ready"| FINAL["Final business plan"]
    CTO -->|"cost review"| CFO["CFO financial review"]
    CFO -->|"too expensive or unrealistic"| CTO
    CFO -->|"business issue"| CEO
    CFO -->|"pricing or market issue"| CMO
    CFO -->|"acceptable"| CMO
    CMO -->|"weak positioning"| CEO
    CMO -->|"feature mismatch"| CTO
    CMO -->|"acceptable"| CEO
    CEO --> FINAL
```
