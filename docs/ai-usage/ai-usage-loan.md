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
| 1 | 2026-10-19 | ChatGPT | §2.1 Preliminary Problem Statement review | Reviewed Section 2.1 from PA0 and compared its business description with the PA1 template and the teacher's two examples. | Questioned the alignment with the template and requested further review. The AI identified project-planning wording and feature-priority labels to remove from 2.1. I reviewed the final wording and each cited claim against its source, and Linh reviewed the section before submission. |
| 2 | 2026-10-20 | ChatGPT | §2 Vision English drafts | Produced English versions of the PA1 Vision content for drafting and comparison. | Both versions were updated to reflect stakeholder and F09 corrections. I compared the final English text with the Vietnamese content for business meaning, checked terminology against the glossary, and confirmed alignment with the agreed scope before submission. |

## PA2 – Software Requirements Specification

| # | Date | Tool (model) | Task / purpose | Prompt summary | How the output was used |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-10-24 | ChatGPT (Codex) | §5 Requirements; §6 Use Case Model; §7 Use Case Specifications | Draft the PA2 BA sections from PA0, PA1, and the template (FRs, business rules, acceptance criteria, use cases) and translate them into Vietnamese. | The draft was reviewed again in row 2; Loan decided policy and scope matters. |
| 2 | 2026-10-27 | Claude | §5 Requirements; §6 Use Case Model; §7 Use Case Specifications | Review the draft against PA1/the PA2 template; write in Vietnamese, propose parameters, add FR/BR/AC, and redraw use cases. The draft had proposed an exception allowing F03 to convert a host's hold. | Loan requested removal of the F03 exception inconsistent with PA1 in the 29/10/2026 revision. F03 uses soft locks for available intervals; hold conversion belongs only to F09 Should. Parameters continue to follow Table 5.3a. |
| 3 | 2026-10-29 | ChatGPT (Codex) | §2 Introduction; §3 Problem Statement; §5 Requirements; §6 Use Case Model; §7 Use Case Specifications; §9 Requirements Traceability Matrix; §10 Requirements Review | Revise F03 to book available intervals through soft locks; limit hold conversion to F09. Synchronize scope, glossary, goals, FR/BR/AC, UCs, diagrams, traceability, and prior review records. | Compare PA1 and Linh's Section 2; check that F03 rejects even the booker's own hold, F09 remains Should, soft locks are atomically replaced by bookings, and IDs remain continuous. Render to check presentation; the team continues content review before baselining. |
| 4 | 2026-10-29 | ChatGPT (Codex) | §3 Problem Statement; §5 Requirements; §7 Use Case Specifications; §9 Requirements Traceability Matrix | Synchronize PA2 with host-defined recruitment targets and remove court-level limits; clarify AC-29 and the Suspended/Active flow in UC-07; update the ID mapping table. | Compare revisions across goals and FR/BR/AC/UC; check q ≤ a, r = a − q, IDs, parameters, and rendering. Retain the agreed F03/soft-lock flow, F09 Should, and administrator permissions; this does not replace the team's baseline review. |
| 5 | 2026-10-29 | ChatGPT (Codex) | §3 Problem Statement; §5 Requirements; §7 Use Case Specifications; §10 Requirements Review | Add skill sorting for F07 in UC-09; synchronize G7, FR-38, BR-13, AC-35, and review records. | Compare PA1 §2.4; check the range's lowest level, both sorting directions, tie-breaking rules, and filter combinations. AC-35 data distinguishes time order from skill order. Check IDs and rendering. |

## PA3 – Software Design

| # | Date | Tool (model) | Task / purpose | Prompt summary | How the output was used |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-11-06 | ChatGPT | §4.1–4.3, §4.5 Draft the domain model, class diagrams, class specifications and state machines | Draft the domain model, class diagrams, class specifications and state machines for Sections 4.1–4.3 and 4.5 using PA2 context. | AI-assisted checks compared the draft with PA2 and the PA3 contracts. Revisions covered Supabase-managed identity, profile roles, claim conversion, recruitment counts and request states. Unresolved inconsistencies were reported for team review. |
| 2 | 2026-11-09 | ChatGPT | Cross-check of PA3 contributions against each other and PA2 | Compare the PA3 contributions with one another and with PA2; identify conflicts in terminology, behavior and traceability. | Findings were tied to document sections and identifiers. Later diagram revisions were compared with the current Google Docs text. Issues outside the edited diagrams, including sequence calls and the F09 payload, were passed to their owners and resolved. |
| 3 | 2026-11-11 | Claude | §4.1–4.3, §4.5, §7 Full-draft conflict review | Reviewed the full PA3 draft for conflicts between Sections 4.1–4.3, 4.5 and 7 and the other sections (Section 5, Section 8 changes, ADRs, UI specifications), and listed inconsistencies within those sections. | Checked each listed conflict against the Section 5 tables and the Section 8 rows. Fixed only the conflicts with Section 5 and left FR-53 traceability and issues in other members’ sections to their owners. |
| 4 | 2026-11-14 | Claude | §4.2, §4.3, §4.5.7 Align wording with Section 5 | Revised wording in Sections 4.2.2, 4.2.5, 4.2.7, 4.3.1–4.3.8 and 4.5.7 to match Section 5: removed email, venueId, configurationVersion, decidedBy and invalidReason; added the post title and description and the group skill range and message of a join request; aligned Booking source values with bookings.source; stated that BookingStatus and q follow Sections 5.2.5 and 5.3.1; aligned phone visibility with BR-16 and FR-45. | Compared every edited row with the matching table and column in Section 5 and with Section 8 changes 12, 13 and 15, and re-read the edited sections after each change. The invalidation rule after a skill-range edit was agreed with Minh. |
| 5 | 2026-11-16 | Claude | §4.2.5, §4.5.6–4.5.7 Apply team review comments | Applied two team review comments: added groupSkillRange and message to RecruitmentService.submitRequest, and extended the invalidation rule in Sections 4.5.6 and 4.5.7 to the group skill range (BR-22). | Checked the wording against Section 8 change 15 and BR-22, and added the JoinRequestCommand row to Section 4.2.5. |
| 6 | 2026-11-19 | Claude | §4.1, §4.2, §4.5 Figure label check | Compared Figures 4.1a–4.1b, 4.2a–4.2d and 4.5a–4.5g with the revised text and Section 5, and listed the figure labels to update (UnitOfWork locks, C5 and C6 attributes, PostImage and Notification fields, image multiplicity, join-request invalidation label). | Checked each listed label against the class specifications and the Section 5 tables. Figures 4.1b, 4.2b, 4.2c, 4.2d, 4.5f and 4.5g were then updated by hand and re-checked against Section 5. |

## PA4 – Test Plan & Test Cases

| # | Date | Tool (model) | Task / purpose | Prompt summary | How the output was used |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-11-25 | Claude | §4.1–4.2 Draft acceptance test cases, specifications and notation table | Supported drafting the acceptance test cases TC-70–TC-89 in Section 4.1, the six specifications in Section 4.2 (TC-73, TC-74, TC-77, TC-80, TC-85, TC-86) and the notation table. | Each test case was compared with the PA2 acceptance criteria, business rules and use cases, the PA3 parameters and the PA3 mockups of G-02, M-03 and P-03. Changed after review: the two cancellation cases were merged into TC-75 to keep the TC-70–TC-89 range; TC-85 was added for UC-14; TC-78 got the AC-35b run; button names were aligned with PA3 ("Book now", "Confirm booking", "Publish and hold court"); test accounts follow Table 2.5c; expected prices were added; specification headings follow the team numbering. |
| 2 | 2026-11-30 | Claude | §3.1–3.2 Review test design and TC-40–TC-69 | Supported the review of Minh's Section 3.2 and TC-40–TC-69 and Linh's Section 3.1. | Each finding was checked against PA2 and PA3 before it was sent to the section owner. Loan chose which findings to report, for example the TC-83 → TC-86 reference in DT-3, the BR-03 start-time boundary and the missing group skill-range partition. |

## PA5 – Implementation, Testing & Deployment
