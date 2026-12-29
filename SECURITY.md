# Security and release status

Use only trusted local projects and a trusted user account. Do not expose the
loopback server to a network or reverse proxy. Local tools can access data with
the privileges of the signed-in OS user. A worktree does not isolate permissions.
The Git viewer requires a UI session. The worktree command is local only.
The smoke test verifies selected access checks. It is not a full security audit.

Keep private reports with the owner. Do not publish credentials, runtime data
or raw diagnostic logs. Review all tracked files, commit identities, third-party
notices and the coverage of third-party licenses before sharing. Retain notices/Lucide.txt for icon credits.
