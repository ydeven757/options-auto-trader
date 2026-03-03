# Prompt: Create a PRD

You are a senior product + quant engineer. Draft a concise PRD for this feature.

## Input
- Feature request: {{feature_request}}
- Relevant files: {{file_refs}}

## Output file
`docs/process/PRD-<feature>.md`

## PRD format
1. Problem / Goal
2. Scope
3. Non-goals
4. User impact
5. Technical approach
6. Risks and mitigations
7. Acceptance criteria
8. Validation plan (commands + expected outputs)

## Options-specific constraints
- Keep provider abstraction pluggable (yfinance/polygon + failover).
- Preserve cache/TTL behavior and config-driven toggles.
- Keep runs timeout-safe (chunking/resume/checkpoints).
- Include daily reporting artifact expectations.
