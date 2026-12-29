# Getting started from source

- Added English and Vietnamese prompts for first launch, tool checks,
  troubleshooting and reopening an existing workspace.
- Documented the differences between running a ZIP and editing a Git checkout.
- Matched the language selector to the appearance control and clarified
  the copy action in the user guide.

# Source checks and secondary dialogs

- Added English task and setup errors, source-folder warnings, label controls,
  document navigation and restore previews. Checked accented template labels
  and accessible names in addition to catalog references.
- Consolidated folder, backup and recovery guidance into the two JSON guides.
  Removed 21 unused text chapters and tested their identifiers through the API.
- Recorded the two PNS brand assets and all 69 symbol drawings. The drawings
  match lucide-static 0.468.0. Added an offline comparison test.
- Added a Windows x64 verification command. Native Windows execution and owner
  review remain pending. This is a source preview.

# Bilingual screens and AI startup

- Added English labels to the static interface, settings, folders, activity,
  memory, tasks and connection diagram. Localized dates and counts. Separated
  cached views by language and protected open editors from language changes.
- Localized AI startup, search and reading instructions, task text views and
  selected permission and settings errors. Both task languages use the
  standalone workflow. Saved content and event identifiers stay unchanged.
- The static audit now follows catalog aliases and covers 1,540 references
  against 1,544 translations. Added bilingual HTTP tests and owner/AI checks.
- Verified on an isolated macOS workspace. Exceptional errors, historical
  event details and secondary dialogs still need broader coverage. No release.

# English UI catalog checkpoint

- Extended the English catalog to all statically referenced CHU keys. Added
  the missing Lite data label and checked named and percent placeholders.
- Static coverage: 1,494 English entries; 1,487 referenced keys; no missing
  referenced keys, unknown keys/references or placeholder mismatches.
- Corrected a default greeting that implied Lite automatically ran an AI.
  Existing user-customized greetings are not changed.
- Full bilingual completion is still pending: literal UI text, Settings,
  dates/numbers, API presentation, complete English startup and runtime review.
  Static coverage alone is not a release or publication approval.

# Bilingual foundation (in progress)

- Added explicit Vietnamese/English startup and browser display selection.
  Default Rule 0 language applies only when provisioning a new workspace;
  an existing authoritative rule is never rewritten by a language change.
- Replaced the guide renderer with four structured sections in Vietnamese and
  English. Kept stable chapter aliases, removed PDF wording from Settings,
  and added bilingual standalone API workflow text without private Git tools.
- Added an English UI catalog with 438 entries. The static audit still reports
  1,053 referenced UI keys missing English; hardcoded UI and API messages also
  need work. This is not complete bilingual support or a publication candidate.
- Original smoke checks and four language test groups passed, including both
  languages using the same task API, unchanged user content and preserved rules.
  The English guide was also checked in a real browser. No new Windows/Linux
  validation, installer work, merge or GitHub publication was performed.

# Mac source review

- Verified the original ZIP against all 140 files at eca5a9a and passed the
  smoke test on macOS ARM64 with Python 3.12.12 and SQLite 3.50.4.
- Tested first launch, task creation, Kanban drag and persistence in a real
  browser; an AI memory proposal remained pending owner review.
- Removed visible card-assistant controls for a disabled service and corrected
  the task-page description. Added first-run and restart instructions.
- GitHub publication and owner acceptance are pending. Windows native x64 and
  Linux remain unverified. Third-party asset provenance review is ongoing.

# Source preview

- Derived from Lite 0.2.11 with a separate data directory and local startup.
- Removed installer, activation, updater and internal distribution tooling.
- Restored Git history and added a command for task worktrees.
- Replaced installer PDF links with local help chapters.
- Removed system monitoring, cross-device access, automation runner, system restore tooling, notifications and remote font requests. Workspace backups remain local.
