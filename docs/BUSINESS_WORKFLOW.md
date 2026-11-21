# Business workflow — autonomous Vitrin

Status: derived process baseline. This is a native system workflow, not an execution-prompt library.

## Design rule

The bot executes this workflow internally through its orchestrator and approved tools. It does not ask the owner to copy/paste prompts or run stages manually. The stages below are based on the project baseline W01, which in turn references the specialist workflow. The prompt files A-01..A-15 are not embedded or used as runtime instructions.

## Stages

| System stage | W01 reference | Purpose | Main output | Gate |
|---|---|---|---|---|
| S01 Baseline and scope | A-01 | Confirm mission, constraints, known facts, boundaries and success criteria | Versioned business baseline | Scope and unknowns recorded |
| S02 Market research | A-02 | Gather dated evidence about Iran market, competitors, needs and payment signals | Evidence register and market report | Sources and limitations recorded |
| S03 Customer segment selection | A-03 | Compare candidate segments using consistent criteria | Ranked candidate segments | Selection supported by evidence |
| S04 Demand validation | A-04 | Test real need, frequency, urgency, alternatives and willingness-to-pay signals | Validation report | Weak evidence returns to S02/S03 |
| S05 Value proposition | A-05 | Define a clear, evidence-backed offer and differentiation | Value proposition candidates | Claims must be demonstrable |
| S06 Service/product design | A-06 | Define scope, inputs, outputs, exclusions, acceptance criteria, cost and delivery method | Service/product specification | Complete measurable scope |
| S07 AI capability validation | A-07 | Test each proposed capability in normal, incomplete and edge cases | Test evidence and capability limits | Critical errors or missing independent QA block launch |
| S08 Brand identity | A-08 | Set positioning, voice, identity and character | Brand guide | Depends on S01 and S05 |
| S09 Content system | A-09 | Research, plan, produce and QA useful sourced content | Editorial system and drafts | Depends on S08; external publication requires exact owner approval |
| S10 Audience and lead acquisition | A-10 | Build measurable, non-spam audience and lead workflows | Lead pipeline and metrics | Depends on S05 and S09 |
| S11 Order qualification | A-11 | Compare real requests with tested scope, capacity and risks | Qualified, declined or clarification-needed order record | Out-of-scope or critical uncertainty is blocked |
| S12 Pricing and proposal | A-12 | Calculate costs and prepare scope, price and terms | Proposal and message draft | No unsupported prices; external communication approval-gated |
| S13 Project execution | A-13 | Execute only validated work methods and preserve artifacts | Versioned deliverables and execution log | Only within tested capability and approved order scope |
| S14 QA and delivery | A-14 | Check acceptance criteria, defects, evidence and delivery package | QA report and delivery package | Critical defects return to S13; delivery message is a separate outbound approval |
| S15 Analytics and improvement | A-15 | Measure audience, leads, conversion, revenue, cost, quality and owner effort | KPI report and improvement backlog | Changes use evidence; strategic changes escalate |

## Dependencies

- S08 depends on S01 and S05.
- S09 depends on S08.
- S10 depends on S05 and S09.
- S11 through S15 apply to real orders only after a service has passed S06 and S07.
- A failed demand validation may return to S02/S03.
- A failed capability test blocks the offer or sends it back to S06/S07.
- A failed QA gate returns the affected work to S13.
- S15 may trigger evidence-backed returns to earlier stages.

## Owner involvement

Internal research, analysis, drafting, task decomposition, file creation and QA continue autonomously. The owner is involved only for genuine business choices, new cost authorization, and the exact outbound action approval required by the current owner policy. A pending outbound approval never blocks unrelated internal work.

## Evidence discipline

Every important statement is labeled as source-backed, external-source-backed, owner-provided, inference, hypothesis or unknown. Keep source URL, observation date, confidence and limitations. Never fabricate demand, payments, customers, portfolio items, capability, revenue or uptime.

## Initial business evidence

W02 is an initial desktop research report, not a market validation. It records limited project-level demand signals in digital content, AI video/image, AI agents, app/API work and Eitaa automation. It explicitly says none of these options has passed demand validation or capability testing. Digital content assisted by AI with human review was ranked as the first research priority only, not approved as a service. The system must continue validation rather than treating W02's tentative ranking as a final offer.

## Runtime state model

Each stage has: not_started, ready, running, blocked, needs_owner_decision, qa_pending, completed, failed, or superseded. Every transition stores actor, timestamp, evidence, input versions, output artifact references, and reason. Stage completion requires its gate to pass. Dependencies must be checked by deterministic code; AI cannot self-declare a stage complete without gate evidence.
