# Agent Agency — integration guide for the 20 new skills (60 agents total)

This is an **add-on pack**, not the full system. It adds 20 agents to a system
that already has 40, taking the team to **60 agents**. It contains **no API
key and no .env file** — your own `.env` stays exactly where it is.

## What is inside
- `skills/<agent-id>/SKILL.md` — one full skill file per new agent (20 folders)
- `ALL_MORE_SKILLS.md` — all 20 skills in one readable file
- `agents-new-20.json` — registry entries for only the 20 new agents
- `agents-60.json` — the full 60-agent registry (previous 40 + new 20)
- `ROUTING_UPDATES.md` — the exact routing phrases and duplicate guards
- `tests/test_more_skills.py` — a no-install check that the pack is complete
- `CHANGELOG.md` — what changed in this update

## The 20 new agents
1. Client Reporting Agent — Monthly results clients understand (`skills/client_reporting/SKILL.md`)
2. Proposal Writer — Formal proposals and RFP responses (`skills/proposal_writer/SKILL.md`)
3. Contract Review Agent — Clause risks before you sign (`skills/contract_review/SKILL.md`)
4. Meeting Notes to Tasks Agent — Decisions turned into owned tasks (`skills/meeting_tasks/SKILL.md`)
5. Brand Audit Agent — Brand consistency and gap checks (`skills/brand_audit/SKILL.md`)
6. Competitor Watch Agent — Competitor moves, tracked weekly (`skills/competitor_watch/SKILL.md`)
7. Ad Campaign Manager — Paid ads planned and measured (`skills/ad_campaign/SKILL.md`)
8. Landing Page Builder — Pages built to convert one action (`skills/landing_page/SKILL.md`)
9. Funnel Builder — Lead-to-client journey design (`skills/funnel_builder/SKILL.md`)
10. WhatsApp Support Agent — Fast, polite WhatsApp replies (`skills/whatsapp_support/SKILL.md`)
11. Chat Support Agent — Live chat answers and handover (`skills/chat_support/SKILL.md`)
12. Review Manager — Reviews requested, answered, learned from (`skills/review_manager/SKILL.md`)
13. Influencer Outreach Agent — Creator partnerships, properly briefed (`skills/influencer_outreach/SKILL.md`)
14. PR & Press Release Agent — Stories journalists can use (`skills/pr_press/SKILL.md`)
15. Event Planner Agent — Events planned without chaos (`skills/event_planner/SKILL.md`)
16. Training & SOP Writer — How work gets done, written down (`skills/training_sop/SKILL.md`)
17. Deliverable Quality Checker — Pre-delivery check on every deliverable (`skills/quality_checker/SKILL.md`)
18. Data Entry Cleaner — Messy lists made usable (`skills/data_cleaner/SKILL.md`)
19. Translation & Localization Agent — Content adapted for each market (`skills/localization/SKILL.md`)
20. Accessibility Checker — Usable for every visitor (`skills/accessibility/SKILL.md`)

## Integrate properly, step by step
1. **Back up first.** Copy your current system folder somewhere safe. If
   anything looks wrong, you can return to the backup in one minute.
2. **Unzip this pack** into a separate folder. Do not unzip it over your
   system yet.
3. **Check the pack** (optional, no installation needed):
   `python3 tests/test_more_skills.py` inside the unzipped pack.
   It should print `OK — 20 new skills, 60-agent registry, no duplicate ids`.
4. **Copy the skill folders.** Copy every folder inside the pack's `skills/`
   into your system's `skills/` folder. You should then have 60 skill folders.
5. **Update the agent registry.** Either replace your agents registry file
   with `agents-60.json`, or append the entries from `agents-new-20.json` to
   your existing registry. Do not do both — that would duplicate agents.
6. **Apply the routing updates** in `ROUTING_UPDATES.md`: each new agent has
   specific phrases (for example "review this contract", "whatsapp reply",
   "accessibility audit") so tasks land on the right specialist and the new
   agents do not steal each other's work.
7. **Keep your .env untouched.** This pack never contains a key. If your
   doctor later says `key ready: False`, your `.env` was not copied into the
   new folder — copy your own `.env` across, never download one.
8. **Verify.** Run `python3 main.py doctor`. The line to check is
   `Agents loaded: 60`. If it still says 40, the registry step (5) was not
   applied to the folder you are running.
9. **Restart and check the dashboard.** Stop the old server, run your serve
   command again, open the dashboard, and confirm the new agents appear with
   working on/off toggles. Try the "New 20 + QA" preset if your build has it.
10. **Smoke-test routing.** Try: "Write a proposal document for a new
    client", "Draft WhatsApp support replies", "Check our website
    accessibility", "Review this contract". Each should pick the matching new
    agent, with QA Checker last.

## Other updates included for clean integration
- **Duplicate guards:** Translator = document translation;
  Translation & Localization = market adaptation (RTL, currency, formats).
  Legal & Contracts = templates and checklists; Contract Review = checking a
  contract you received. Deliverable Quality Checker = pre-delivery check;
  QA Checker = the final gate that always runs last and cannot be switched off.
- **Presets:** "All 60 agents" replaces "All 40 agents"; a "New 20 + QA"
  preset activates only the new skills for testing.
- **Counts:** every "40 agents" label, search placeholder and counter should
  now read 60 (or count the registry dynamically, which is better).
- **Word-boundary routing:** match routing phrases on word boundaries (allowing a plural s/es), so short keys do not fire inside other words — for example "app" must not match inside "WhatsApp".
- **Privacy unchanged:** documents first, connected tools second, internet
  only after the user approves the exact question. No new agent sends,
  posts, books or pays anything without explicit approval.

## If something breaks
Restore the backup from step 1, then repeat steps 4–6 only. The two common
causes are: registry replaced in the wrong folder (doctor still shows 40),
or both registry options applied (duplicate agent ids — the test in step 3
catches this).
