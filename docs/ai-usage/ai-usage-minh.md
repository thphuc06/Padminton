# AI Usage Log – Nguyễn Hữu Gia Minh (24127078)

Team T05 – Padminton · Role: Developer / Designer / Tester

## Rules
- Log every significant use of AI tools (drafting, coding, debugging, translating).
- Add an entry the same day, then copy it to #ai-usage-log on Discord.
- Never put secrets, API keys, .env files or personal data into AI tools.
- Write "No AI tools were used" for a PA if none were used.

## PA0 – Project Idea & Team Contract

| #   | Date       | Tool (model) | Task / purpose                                | Prompt summary                                                                                                                                       | How the output was used                                                                                                                                                                                                                             |
| --- | ---------- | ------------ | --------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | 2026-10-10 | Claude       | §2.6 Platform and Technology Ideas            | Drafted section 2.6 Platform and Technology Ideas: the tech stack by layer, a short high-level architecture, wireframe tools and a cost estimate for hosting. | Checked that the stack covers all features in 2.4. Cut the stack to seven core technologies, added Docker, replaced the diagram with a short text and removed details beyond PA0. Checked the prices on the providers' official pricing pages. |
| 2   | 2026-10-11 | Claude       | §3.4 Developer, Designer and Tester work split | Proposed the split of Developer, Designer and Tester work among members (main and backup roles, V-model test levels).                                | Compared the proposal with the role table agreed by the team. Asked for a specific role per member and a narrower scope for backup roles. The final split is to be confirmed by each member before submission.                                   |
| 3   | 2026-10-11 | Claude       | §2.4 review and consistency check (§2.2–2.7)  | Reviewed the Main Features (2.4) and checked consistency between team members' sections (2.2–2.7).                                                  | Checked each comment against the original documents. Feature changes were decided by the feature owner and the team.                                                                                                                              |

## PA1 – Project Proposal & Plan

| #   | Date       | Tool (model) | Task / purpose                          | Prompt summary                                                                                            | How the output was used                                                                                                         |
| --- | ---------- | ------------ | --------------------------------------- | --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| 1   | 2026-10-17 | Claude       | §3.2 Technology Stack                   | Drafted section 3.2 Technology Stack, including the requirement-to-technology table.                      | Checked each choice against the feature list and the risk register (R2, R5, R6).                                                |
| 2   | 2026-10-17 | Claude       | §3.3 Hardware and Operating Environment | Drafted section 3.3 Hardware and Operating Environment, including the free-plan constraints.              | Checked the plan limits on the providers' pricing pages.                                                                        |
| 3   | 2026-10-18 | Claude       | §4.6 Human resources and cost estimate  | Drafted section 4.6, with web research on junior salaries, hosting prices and the exchange rate.          | Recalculated effort per member and per WBS branch from Section 4.3; checked the figures on the cited sources.                   |

## PA2 – Software Requirements Specification

| #   | Date       | Tool (model) | Task / purpose                                 | Prompt summary                                                                                                                                       | How the output was used                                                                                                                                                                     |
| --- | ---------- | ------------ | ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | 2026-10-27 | Claude       | §5.2 Non-Functional Requirements               | Drafted section 5.2 Non-Functional Requirements using Sommerville's product, organisational and external categories.                                 | Checked each metric against PA1 §3.2–3.3 and the risk register; verified the cited standards (WCAG 2.2, OWASP) and Law No. 91/2025/QH15 on the original sources.                           |
| 2   | 2026-10-29 | Claude       | §5.2 NFR alignment with the revised Section 5  | Updated the NFRs to match the agreed Section 5 (soft lock, external bookings, photo rule, time-based rules) and added FR/BR references.               | Compared each NFR with Table 5.3a, BR-01–BR-22 and the screen codes in Section 8; revised NFR-03, NFR-08 and NFR-11 after the BA’s review to match BR-17, FR-40/FR-45 and testable concurrency conditions. |
| 3   | 2026-11-01 | Claude       | Review of §5.1, §7 and §8 for consistency      | Reviewed the functional requirements (5.1), use case specifications (7) and mockups (8) for consistency.                                             | Checked each reported issue against the documents and sent the confirmed ones to the section owners.                                                                                       |

## PA3 – Software Design

## PA4 – Test Plan & Test Cases

## PA5 – Implementation, Testing & Deployment
