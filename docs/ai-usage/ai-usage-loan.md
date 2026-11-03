# AI Usage Log – Bùi Thị Bích Loan (24127072)

Team T05 – Padminton · Role: Business Analyst

## Rules
- Log every significant use of AI tools (drafting, coding, debugging, translating).
- Add an entry the same day, then copy it to #ai-usage-log on Discord.
- Never put secrets, API keys, .env files or personal data into AI tools.
- Write "No AI tools were used" for a PA if none were used.

## PA0 – Project Idea & Team Contract

| # | Date | Tool (model) | Task / purpose | Prompt summary | How the output was used |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-10-10 | ChatGPT | PA0 problem statement and similar-product research | Help find player feedback, research studies, and product information to support the problem statement and comparison of similar products. | Checked source types and publication details during AI-assisted research. Reading the cited passages and recording which claims to retain, revise, or remove remain pending. |
| 2 | 2026-10-11 | ChatGPT | PA0 soft-lock analysis | Help analyze the effects of soft locks on game organization, court booking, scope, and risks. | Team agreement on business rules is pending. The selected approach, revised rules, and their alignment with the use cases will be recorded after that decision. The current analysis is not a system test result. |
| 3 | 2026-10-13 | ChatGPT | PA0 English translation | Translate PA0 sections from Vietnamese into English while preserving the document structure, references, and business meaning. | Member review is pending. The translation still needs comparison with the Vietnamese original, a terminology check, and corrections to any wording that changes the intended requirements or team responsibilities. |

## PA1 – Project Proposal & Plan

| # | Date | Tool (model) | Task / purpose | Prompt summary | How the output was used |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-10-19 | ChatGPT | §2.1 Preliminary Problem Statement review | Reviewed Section 2.1 from PA0 and compared its business description with the PA1 template and the teacher's two examples. | Questioned the alignment with the template and requested further review. The AI identified project-planning wording and feature-priority labels to remove from 2.1. Final wording and cited claims still need self-review and Linh's review. |
| 2 | 2026-10-20 | ChatGPT | §2 Vision English drafts | Produced English versions of the PA1 Vision content for drafting and comparison. | Both versions were updated to reflect stakeholder and F09 corrections. Final comparison for business meaning, consistent terminology and alignment with the agreed scope is pending. |

## PA2 – Software Requirements Specification

| # | Date | Tool (model) | Task / purpose | Prompt summary | How the output was used |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-10-24 | ChatGPT (Codex) | §5 Requirements; §6 Use Case Model; §7 Use Case Specifications | Draft the PA2 BA sections from PA0, PA1, and the template (FRs, business rules, acceptance criteria, use cases) and translate them into Vietnamese. | The draft was reviewed again in row 2; Loan decided policy and scope matters. |
| 2 | 2026-10-27 | Claude | §5 Requirements; §6 Use Case Model; §7 Use Case Specifications | Review the draft against PA1/the PA2 template; write in Vietnamese, propose parameters, add FR/BR/AC, and redraw use cases. The draft had proposed an exception allowing F03 to convert a host's hold. | Loan requested removal of the F03 exception inconsistent with PA1 in the 29/10/2026 revision. F03 uses soft locks for available intervals; hold conversion belongs only to F09 Should. Parameters continue to follow Table 5.3a. |
| 3 | 2026-10-29 | ChatGPT (Codex) | §2 Introduction; §3 Problem Statement; §5 Requirements; §6 Use Case Model; §7 Use Case Specifications; §9 Requirements Traceability Matrix; §10 Requirements Review | Revise F03 to book available intervals through soft locks; limit hold conversion to F09. Synchronize scope, glossary, goals, FR/BR/AC, UCs, diagrams, traceability, and prior review records. | Compare PA1 and Linh's Section 2; check that F03 rejects even the booker's own hold, F09 remains Should, soft locks are atomically replaced by bookings, and IDs remain continuous. Render to check presentation; the team continues content review before baselining. |
| 4 | 2026-10-29 | ChatGPT (Codex) | §3 Problem Statement; §5 Requirements; §7 Use Case Specifications; §9 Requirements Traceability Matrix | Synchronize PA2 with host-defined recruitment targets and remove court-level limits; clarify AC-29 and the Suspended/Active flow in UC-07; update the ID mapping table. | Compare revisions across goals and FR/BR/AC/UC; check q ≤ a, r = a − q, IDs, parameters, and rendering. Retain the agreed F03/soft-lock flow, F09 Should, and administrator permissions; this does not replace the team's baseline review. |
| 5 | 2026-10-29 | ChatGPT (Codex) | §3 Problem Statement; §5 Requirements; §7 Use Case Specifications; §10 Requirements Review | Add skill sorting for F07 in UC-09; synchronize G7, FR-38, BR-13, AC-35, and review records. | Compare PA1 §2.4; check the range's lowest level, both sorting directions, tie-breaking rules, and filter combinations. AC-35 data distinguishes time order from skill order. Check IDs and rendering. |

## PA3 – Software Design

## PA4 – Test Plan & Test Cases

## PA5 – Implementation, Testing & Deployment
