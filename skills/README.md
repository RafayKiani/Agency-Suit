# Agent skills

Twenty specialist agents, one skill file each. Every skill defines the
agent's mission, skills, workflow, inputs, outputs, quality bar,
guardrail, handoff and output contract. The same definitions power the
router, the dashboard and the prompts (`app/data/agents.json`), so the
documentation and the running system never drift apart.

| Agent | Department | Role | Skill |
| --- | --- | --- | --- |
| Researcher | Core | Markets, companies and verified facts | [researcher/SKILL.md](researcher/SKILL.md) |
| Analyst | Core | Decisions, scoring and trade-offs | [analyst/SKILL.md](analyst/SKILL.md) |
| Editor | People | Documents, resumes and clear copy | [editor/SKILL.md](editor/SKILL.md) |
| Outreach Agent | Growth | First messages and follow-ups | [dm/SKILL.md](dm/SKILL.md) |
| Design Agent | Product | UX, UI and brand experience | [designer/SKILL.md](designer/SKILL.md) |
| Product Manager | Product | Roadmaps, PRDs and delivery | [pm/SKILL.md](pm/SKILL.md) |
| AI Builder | Engineering | Prototypes, agents and automation | [builder/SKILL.md](builder/SKILL.md) |
| Content Agent | Content | Posts, stories and scripts | [content/SKILL.md](content/SKILL.md) |
| Learning Coach | Engineering | Concepts, direction and skills | [coach/SKILL.md](coach/SKILL.md) |
| Chief of Staff | Operations | Priorities and follow-through | [chief/SKILL.md](chief/SKILL.md) |
| Career Agent | People | Roles, applications and growth | [career/SKILL.md](career/SKILL.md) |
| Sales Agent | Growth | Proposals, pricing and scope | [sales/SKILL.md](sales/SKILL.md) |
| Finance Agent | Operations | Budgets, invoices and negotiation | [finance/SKILL.md](finance/SKILL.md) |
| Security Agent | Operations | Keys, privacy and safe sharing | [security/SKILL.md](security/SKILL.md) |
| DevOps Agent | Engineering | Deployment and reliability | [devops/SKILL.md](devops/SKILL.md) |
| Meeting Agent | Operations | Agendas, notes and actions | [meeting/SKILL.md](meeting/SKILL.md) |
| Media Producer | Content | Video, episodes and channels | [kids/SKILL.md](kids/SKILL.md) |
| Data Agent | Product | Metrics, funnels and experiments | [data/SKILL.md](data/SKILL.md) |
| Prompt Architect | Engineering | Agent prompts and evaluations | [prompt/SKILL.md](prompt/SKILL.md) |
| QA Checker | Core | Final check before anything leaves | [qa/SKILL.md](qa/SKILL.md) |

## Shared contract

- Planning costs 0 tokens. Work starts only after the user approves the plan.
- Every agent replies as **Result / Evidence-unknowns / Handoff**.
- QA Checker always runs last, as deterministic code (0 tokens).
- Nothing is sent, submitted or posted without final approval.
