# Session Summary Template (Append-Only)

Every summary entry must be appended at the end of `session_summary/agent_session_summary.md`.

```markdown
## <YYYY-MM-DDTHH:MMZ> — <AREA>: <short description> — env=<local|dev|test|prod> build_id=<id|na>

Owner: <name/team>
Agent: <codex|human|...>
Goal: <one sentence>

Environment: <cloud/local> `<env>`
Objective: <short statement>

### In-Session Log (append as you go)
- <HH:MMZ> — Started: <task> — status: <running>
- <HH:MMZ> — Change: <what changed> — file: <path>
- <HH:MMZ> — Decision: <decision> — why: <reason>
- <HH:MMZ> — Result: <test> — outcome: <pass/fail>

### Checkpoints
- [ ] <checkpoint 1>
- [ ] <checkpoint 2>
- [ ] <checkpoint 3>

### Edge cases observed (optional)
- <symptom> -> <cause> -> <mitigation>

### Outputs produced (optional)
- Scripts: <path>
- Docs: <path>
- Artifacts: <path>

### Next actions
- [ ] <next action 1>
- [ ] <next action 2>

### Session Report
- Summary: <what happened>
- Decisions: <key decisions>
- Risks/Follow-ups: <what remains>
- Validation: <commands + outcomes>
```
