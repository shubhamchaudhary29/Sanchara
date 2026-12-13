# AI chat history

The AI sessions I used on this assessment, as the brief asks. The links are Claude's own public
share links, so they show each conversation exactly as it happened. Nothing is summarised or edited.

| # | Session | Tool | Link |
| --- | --- | --- | --- |
| 1 | Incubyte assessment planning: reading the brief, the design doc, the two-agent debate, Jira and Notion setup, all 24 tickets (tests, code, PRs, CI), screenshots and the README | Claude (Claude app) | https://claude.ai/share/d3239391-1f5e-4fe5-a67a-a731cd17f060 |
| 2 | Running the project locally | Claude (Claude app) | https://claude.ai/share/2179bf28-0c2f-4d25-bd69-79009045c584 |

## How I worked, and where to see it in the chats

I treated this like a project at a company, not a quick build, and the planning chat follows that order.

1. **Plan first.** Before any code I asked Claude for a design doc that explains what we're building and why each choice was made: language, framework, database, and how the booking rules stay correct. I kept the feature set small and focused on not failing, taking IRCTC-style reliability as the reference.
2. **Get the plan criticised.** I had two agents argue about the plan, one attacking it and one defending it. That debate is where Redis, load testing and deployment got cut, and where edge cases like admin seeding, soft delete and 403 vs 404 were decided before coding.
3. **Split the work into tickets.** The final plan became 24 tickets in Jira, grouped under epics by area, with each ticket's acceptance checklist written down. The same plan went into Notion and `docs/tickets.md`.
4. **Build each ticket test first.** For every ticket the failing tests were written and run first, so they failed for the right reason, and committed as `test(TB-n)`. Then came the smallest code to make them pass, as `feat(TB-n)`. Tests and code were never in the same commit. TB-14 is the clearest example: the test shows the naive booking code selling 50 tickets for 10 seats, and the next commit fixes it with one atomic UPDATE.
5. **Check and merge.** Every ticket went through its own PR linked to Jira. CI ran lint and the full test suite against Postgres, and it merged into `main` only when green, with a merge commit so the red and green commits stay visible.
