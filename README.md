# Padminton

Padminton – a web application that helps badminton players book courts and find other players to join their games.

Team T05 · Introduction to Software Engineering · University of Science, VNU-HCM (HCMUS).

- Discord: https://discord.gg/jr5eK5pS3z
- Task board: https://github.com/users/thphuc06/projects/2

## Team

| Name | Role | GitHub |
|---|---|---|
| Linh | Project Manager | [@nnkhlh376](https://github.com/nnkhlh376) |
| Loan | Business Analyst | [@Bloan0908](https://github.com/Bloan0908) |
| Minh | Developer | [@minhnguyen1210](https://github.com/minhnguyen1210) |
| Phúc | Designer / DevOps | [@thphuc06](https://github.com/thphuc06) |

## Planned tech stack

To be confirmed in PA1 §3.2.

| Layer | Technology |
|---|---|
| Frontend | React + TypeScript |
| Backend | Python + FastAPI |
| Database & storage | PostgreSQL and Storage on Supabase |
| Testing | pytest + Playwright |
| CI/CD | GitHub Actions |
| Hosting | Vercel (frontend), Docker + Render (API) |

## Repository structure

| Path | Content |
|---|---|
| `/src` | Source code |
| `/docs/management` | Project plan; weekly status reports in `/docs/management/weekly/W02` … `/W10` |
| `/docs/requirements` | Vision, SRS, use cases, mockups |
| `/docs/design` | Architecture (C4), ADRs, UML models, UI design |
| `/docs/test` | Test plan, test cases, test reports |
| `/docs/ai-usage` | AI usage logs |
| `/pa/PA1` … `/pa/PA5` | One sub-folder per PA submission (PDF + source files) |
| `/.github` | GitHub Actions (Discord notifications, CI) |

## Setup

Prerequisites:

- Git
- Python 3.12
- Node.js LTS
- Docker Desktop

Clone the repository:

```bash
git clone https://github.com/thphuc06/Padminton.git
cd Padminton
```

Local setup steps for the frontend and backend will be added when the project skeleton is created (week 8, PA4).

## Workflow

- `main` is protected: every change goes through a pull request with at least 1 approval.
- Branch naming: `feat/…`, `fix/…`, `docs/…`, `chore/…`.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) (e.g. `feat: add court search`, `docs: update SRS`).
- Issue titles start with the PA they belong to, e.g. `[PA1] …`.
- Never commit secrets. `.env` files are ignored by Git; `.env.example` lists the required variables.

## Weekly status reports

- File: `docs/management/weekly/W<week>/W<week>-status.docx` (two-digit week, e.g. `W03/W03-status.docx`)
- Due every Wednesday at 21:00 (UTC+7), weeks 2–10.
