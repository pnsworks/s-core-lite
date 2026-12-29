# S Core Lite · PNS Works

## Help someone start Lite

1. Read [English](README.md) or [Tiếng Việt](README.vi.md) in the source
   folder. Reply in the user's language. Confirm the OS and locate
   `app/lite_entry.py` and `tests/smoke.py`. A ZIP must be extracted first.
   No Git history is needed to run Lite. If you cannot execute commands on
   this computer, give the matching README steps and wait for actual results.
2. Run the README checks for Git, Python 3.12 and Python's sqlite3 module
   individually. Check exit codes. If a launcher is missing, look for an
   existing interpreter or Git executable on PATH before proposing installation.
   Reuse working tools. Explain the missing component and obtain permission
   before installing or repairing anything. Recheck after changes. Lite uses
   the Python standard library and requires no Lite account or API key.
3. For a first run, execute the smoke test from the README without Python
   optimization. On failure, stop, explain the first error with private details
   removed and suggest a fix. Use the same verified interpreter throughout.
4. For a new trial choose a fresh writable data folder outside the source.
   Never overwrite an existing folder. For a restart reuse the previous
   launch directory and exact data path. If uncertain which workspace the
   user wants, ask before starting. If already running, use that instance.
5. Use the README launch command with the user's language and `--port 0`.
   Keep the process running. Use its actual printed loopback URL. Check
   `/api/lite/status` for product `S Core Lite` and the intended workspace.
   Read `/api/ai-start?gon=1` at that same origin. Stop on a mismatch,
   redirect, denied access or unreadable Rule 0. Never forward private data.
6. Give the user the verified clickable URL, data location, stop instructions
   and exact restart command for their shell. Explain when the terminal must
   stay open. For a walkthrough, read `/api/lite/manual?lang=vi` or `?lang=en`
   and the relevant chapter. Guide the user through saving a first task and
   copying the AI prompt. A walkthrough alone does not authorize data entry.

## Work on an assigned task

- Read `/api/ai-start?part=phieu&lang=vi` or `?part=phieu&lang=en` on the
  verified instance. Respect the assignment. Never impersonate an owner
  session, read cookies, approve your own proposals or bypass review.
- For source edits, back up first and use a separate worktree in the authorized
  Git project. A downloaded ZIP has no Git history. If a checkout is needed,
  obtain the trusted source URL and keep the original files. Preserve unrelated
  edits. Test with temporary data, report results and rollback instructions.
  Wait for owner approval before merging or publishing.
- Keep runtime data and backups outside the repository. Preserve PNS attribution
  and third-party notices. Exclude personal details, local paths, credentials,
  databases and internal Git history from shared files.
- Maintain one shared core. Preserve existing Rule 0, stored content, API field
  names, status values and source paths across display languages. Use
  `tests/languages.py` and `tests/language_coverage.py` for language changes.
  Static coverage alone cannot verify every screen or message.
