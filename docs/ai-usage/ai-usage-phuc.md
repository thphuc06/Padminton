# AI Usage Log – Trần Hoàng Phúc (24127505)

Team T05 – Padminton · Role: Designer / Tester / DevOps

## Rules
- Log every significant use of AI tools (drafting, coding, debugging, translating).
- Add an entry the same day, then copy it to #ai-usage-log on Discord.
- Never put secrets, API keys, .env files or personal data into AI tools.
- Write "No AI tools were used" for a PA if none were used.

## PA0 – Project Idea & Team Contract

| #   | Date       | Tool (model) | Task / purpose                                     | Prompt summary                                                                   | How the output was used                                                                                                                       |
| --- | ---------- | ------------ | -------------------------------------------------- | -------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | 2026-10-10 | Claude       | §2.4 Main Features and §3.4 Designer responsibilities | Drafted the Main Features table (2.4) and the Designer responsibilities (3.4). | Checked against Loan's scope in 2.7 and the PA0 template. Wording and Must-have choices to be adjusted after team review.                     |
| 2   | 2026-10-11 | Claude       | Discord and GitHub Actions workflow setup          | Set up Discord and the GitHub Actions workflow.                                  | Ran the workflow and checked it against the output. Asked the team to assess the Discord setup to make sure they were satisfied with it.      |

## PA1 – Project Proposal & Plan

| #   | Date       | Tool (model)        | Task / purpose                           | Prompt summary                                                                                                | How the output was used                                                                                                                                 |
| --- | ---------- | ------------------- | ---------------------------------------- | ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | 2026-10-17 | Claude              | §2.4 feature table and out-of-scope list | Drafted the §2.4 feature table (F01–F10 with MoSCoW priorities) and the out-of-scope list from PA0.           | Checked against PA0 §2.4 and §2.7 and the W03 meeting decision; edited the F07 and F09 descriptions. F09 and F10 priorities confirmed with Loan.        |
| 2   | 2026-10-17 | Claude              | §3.1 System Context diagram (C4)         | Explained the C4 model and helped draw the §3.1 System Context diagram in draw.io.                            | Checked against the c4model.com notation and review checklist; fixed labels and legend. Kept the database inside the system boundary, agreed with Minh. |
| 3   | 2026-10-18 | Claude, Claude Code | Repository setup and §6                  | Set up the repository (folders, .gitignore, README, weekly report deadline in the bot config) and drafted §6. | Reviewed the diff, then committed and pushed myself through a pull request reviewed by Minh. §6 checked against the real settings and screenshots.      |
| 4   | 2026-10-21 | Claude Code         | Weekly metrics workflow adjustment       | Changed the metrics bot's weekly cut-off to Wednesday 21:00 (UTC+7) to match the weekly report deadline.      | Reviewed the diff and tested the week calculation with sample dates before committing. Confirmed the new cut-off with the team.                        |

## PA2 – Software Requirements Specification

| #   | Date       | Tool (model) | Task / purpose | Prompt summary | How the output was used |
| --- | ---------- | ------------ | -------------- | -------------- | ----------------------- |
| 1   | 2026-10-27 | Claude       | Visual style and guest/admin mockups in Figma | Proposed the shared visual style (colour, type and spacing tokens, component library) and built the guest and admin mockups in Figma: court list, court details, sign-in prompt, courts, operating hours and price rules, with a clickable prototype and an automated contrast check. | Reviewed each screen in Figma and checked the screen list against Vision §2.4 and PA1 WBS 2.3.1. The WCAG 2.2 AA contrast check showed the focus colour was too close to the primary button, so it was changed. Decided to keep desktop screens only. |
| 2   | 2026-10-27 | Claude       | Player, match and admin schedule mockups | Drafted the player and match screens (sign up, profile, booking, match board, match details, host requests, my matches) and an admin schedule with manual bookings, then revised them over several rounds of my feedback. | Decided the business rules myself and had them applied: one price list for all courts, multi-slot booking, "Create a match" next to "Book now" on the slot-selection screen (G-02), group join requests within a player limit, a required self-reported skill level (FR-02), phone number from the profile, admin bookings for phone customers. Checked against Vision §2.1–2.4; sent the F01, F03 and F05 changes to Loan for the SRS and the draft player screens to Minh for review. |
| 3   | 2026-10-27 | Claude       | Prototype / Mockups section | Filled the Prototype / Mockups section: introduction, accessibility summary, and the screen table linking each screen to its use cases and Figma frame. | Checked that every screen in the table maps to a use case (UC-01–UC-18) and links to the right Figma frame. Removed the visual-style row because it did not map to a use case. |

## PA3 – Software Design

## PA4 – Test Plan & Test Cases

## PA5 – Implementation, Testing & Deployment
