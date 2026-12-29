# S Core Lite

[Tiếng Việt](README.vi.md)

A local task board, project notes, AI memory proposals and read-only Git history.
Your AI assistant runs separately. **One source application and one shared core.**

**Author** PNS · **Developed by PNS Works** · © 2026 PNS

The original PNS code is available under the [MIT License](LICENSE).
Third-party notices remain in effect; see [notices/Lucide.txt](notices/Lucide.txt).

![S Core Lite Kanban Board](docs/images/kanban-en.png)

## First start with an AI assistant

1. On GitHub, choose **Code → Download ZIP**, extract the archive and open
   the folder containing `README.md`, `AGENTS.md`, `app` and `tests` in an AI
   app that can run commands on this computer. Skip the download if you
   already have that folder.
2. Copy this request into the chat.

> Read AGENTS.md and README.md here, check this computer, reuse installed tools, ask before installing anything missing, then test and start S Core Lite in English with a new data folder outside the source, give me the local link and walk me through creating my first task.

3. Open the link on this computer. In **Tasks**, add a task, enter a title
   and goal, then save. To assign work, choose **Tasks → Copy prompt for AI**
   and paste it into the chat.

**Returning user?** Replace “with a new data folder” with “using my previous
data folder”. If you are unsure which folder that was, check the previous
launch command or Settings in the running app before continuing.

A ZIP is enough to run Lite. For source development, copy the repository URL
from **Code → HTTPS** and run `git clone` with that URL. ZIP downloads omit Git
history. Lite requires no product account, Lite API key or `pip install`.

## Run from source

If your AI cannot run local commands, open Terminal or PowerShell in the
folder containing this README. Run one line at a time and **stop on errors**.
The first two lines check Git, Python 3.12 and SQLite. The third tests Lite
with temporary data. The last starts the app. Choose a new folder outside the
source for the first run. Reuse an existing path only to reopen that workspace.

### macOS · Terminal

```sh
git --version
python3 -B -c "import sys, sqlite3; print(sys.version, sqlite3.sqlite_version); sys.exit(0 if sys.version_info[:2] == (3, 12) else 'Python 3.12 required')"
python3 -B tests/smoke.py
python3 -B app/lite_entry.py --language en --no-browser --port 0 --data-dir "$HOME/PNSWorks-Trial"
```

### Windows · PowerShell

```powershell
git --version
py -3.12 -B -c "import sys, sqlite3; print(sys.version, sqlite3.sqlite_version); sys.exit(0 if sys.version_info[:2] == (3, 12) else 'Python 3.12 required')"
py -3.12 -B tests/smoke.py
py -3.12 -B app/lite_entry.py --language en --no-browser --port 0 --data-dir "$env:LOCALAPPDATA\PNSWorks\Trial"
```

### Reopen and troubleshoot

- **Open and stop** — Open the printed `http://127.0.0.1` address including
  its port. Keep the terminal open. Stop with Exit or Ctrl+C. Next time,
  repeat the last command from the source folder with the same `--data-dir`.
  The port may change.
- **Python missing or wrong version** — Try `python3.12` on macOS or the
  full path to an installed Python 3.12 executable. Use that interpreter throughout.
  If missing, install [Python 3.12](https://www.python.org/downloads/) for
  your OS and reopen the terminal.
- **sqlite3 error** — Check the interpreter first. If needed, repair or
  install a Python build with sqlite3 support. No SQLite server is needed.
- **Git missing** — Check PATH. If needed, install [Git](https://git-scm.com/downloads),
  reopen the terminal and repeat the check.
- **Permission denied** — Choose a writable location for new data. For existing
  data, check access to the original folder. Avoid deleting it or running as admin.
- **Busy port or connection lost** — Keep `--port 0` for a free port. If no
  new link appears, check whether Lite is already running for that folder.
  Use the latest printed address on this computer. Keep Lite off the network.
- **Smoke test failed** — Stop before using real data. Share the tool versions
  and first error with private details removed when requesting help.

## Languages and your data

Use `--language vi` for Vietnamese or `--language en` for English. The option
sets the startup presentation language and the default Rule 0 for a **new**
workspace. Existing rules are preserved, including when this option changes.

Use Tiếng Việt / English in the top bar to change the browser's display
language. Save or close an editor before switching. Saved tasks, documents,
memories, identifiers, filenames and owner-approved rules are not translated.
Each workspace has one authoritative Rule 0. Editing it requires owner review.

The offline guide has four sections: Get started, Work with AI, Documents and
AI memory, and Data and backups. AI tools can read it through
`/api/lite/manual?lang=en` or `?lang=vi`; use the stable chapter identifiers in
that response. The task workflow is available at
`/api/ai-start?part=phieu&lang=en` or `?lang=vi`.

AI clients can select English or Vietnamese on `/api/ai-start`, `/api/ai-find`,
`/api/ai-read` and text task views such as `/api/tasks?format=text&lang=en`.
Use the `lang` query parameter or the `X-Lite-Language` header. The query
takes precedence. Without either, Lite uses the startup language. Keep using
the original status codes and field names when writing data.

## AI workflow

Open Tasks → Copy prompt for AI and paste it into an AI with tools on this
computer. Ask it to read Rule 0 at your actual Lite URL before working.
Assign a small task, review its handoff, and accept the result yourself.
Memory proposals await your approval and are not confirmed memories until
approved. Never give an AI owner cookies or passwords.

## Backups and source updates

Keep workspace data outside this repository. Check the active directory in
Settings. By default, macOS uses `~/Library/Application Support/PNSWorks/SCoreLite`
and Windows uses `%LOCALAPPDATA%\PNSWorks\SCoreLite`.

Before updating source, test it with a copy of your data. Keep the previous
source and a corresponding data backup. Stop Lite before copying a whole
workspace manually. Back up externally linked projects and documents separately.
Keep Git worktrees with their original repository.

## Git history and worktrees

Put a trusted Git repository in `projects/<name>` in your data directory.
Open Tasks → Git history to read its commits through the owner interface.
The repository needs an initial commit before a worktree can be created.

After receiving permission to work on a task, an AI may run:

```sh
python3 -B app/lite_worktree.py "/path/to/project" CV-12
```

Use the actual project path and task identifier. This creates `ai/CV-12` and
prints a separate directory beside the project. It stops if the branch or
worktree already exists. Review `git status`, new files and `git diff`, commit
the assigned changes, then review `git diff HEAD...ai/CV-12` in the original
repository before deciding whether to merge. Nothing is merged or pushed
automatically. A worktree shares the signed-in OS user's permissions.

## Validation and limitations

The original source preview was tested on macOS ARM64 and with Windows x64
Python under Windows 11 ARM emulation. Native Intel/AMD Windows and Linux
remain unverified. Changing interface language does not add cross-language
semantic search. See [SECURITY.md](SECURITY.md).

For source development, run `python3 -B tests/languages.py` to check language
boundaries. `python3 -B tests/language_coverage.py` checks statically referenced English UI
keys and interpolation placeholders. This audit currently passes. Passing it
does not prove that literal screen text and API messages have been translated.

### Source and Windows checks

See [Visual assets](notices/Assets.md) for the icon inventory and offline
verification command. On a physical Intel or AMD Windows PC, extract the ZIP
to a new folder and run `py -3.12 -B tests/windows_native.py`. The script
checks the reported processor vendor, Python, SQLite and Git, then runs the
asset, language and smoke tests with temporary data. It does not install tools.
Record the ZIP digest and hardware separately. An emulated run cannot establish
native compatibility.

For the browser check, start a fresh workspace as described above. Save a
test task, switch languages twice and check its ID, title and status. Try
switching with the task editor open. Verify the draft stays open, then close
the editor and inspect Settings, the guide, Git history and backup verification.
