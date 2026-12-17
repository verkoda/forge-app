# FORGE repository instructions

Capture continuously. Develop deliberately. Release intentionally.

## Intake and approval

GitHub Issues is the authoritative backlog. The owner can record a bug, observation, visual concern or idea in ordinary language. Filing an issue gives no permission to develop or deploy. Developers investigate, check duplicates and dependencies, classify, prioritize and recommend coherent batches. Clarify only decisions that affect the work. Agree on scope and acceptance criteria before coding. Never invent requirements or silently expand scope.

Use `bug` for incorrect behavior, `enhancement` for improvements, `feature` for new capabilities, `design` for appearance or experience and `maintenance` for reliability or housekeeping. Preserve discussion and history. Ask about uncertain or stale issues before changing their status.

## Development and review

Keep `main` stable and owner-approved. Inspect local status and fetch current refs before starting. Preserve unfinished and unrelated work, including untracked files. Use a separate worktree or clone when necessary. Create a short-lived branch from the current target specified below. Never push directly to a stable branch. Use synthetic or appropriately sanitized test data and test before proposing a merge.

Every pull request must include

- Linked issues using “Refs #…”, a plain-English summary, scope, exclusions and acceptance criteria.
- Tests performed with actual results, pending checks, known risks and limitations. Include screenshots or a testable preview for visual work when practical.
- Deployment consequences, verification plan and recovery instructions. Keep issues open through deployment verification. Avoid automatic closing keywords.

Obtain explicit owner approval for production merges and deployments. Approval of a merge that deploys must cover that deployment, including documentation-only rebuilds. Recheck the reviewed tip and base, actual deployment configuration and any approvals immediately before merging.

## Release and recovery

Group related approved issues into releases. Never increment versions for repository housekeeping. Verify what actually shipped before tagging the exact shipped commit with an annotated version tag and publishing accurate GitHub Release notes. Report only tests performed. Verify the deployed application against acceptance criteria before closing completed issues and record evidence on each issue. Keep issue history.

Check dependent PRs and later commits before merging. Preserve valuable original tips before squash merges with annotated `archive/<branch>` tags. Verify the remote tag object and resolved commit, then compare the resulting content. Automatic deletion can occur at merge time. Preserve any remaining work separately before merging or defer the merge. Remove safely preserved temporary branches after merge.

Protect recovery branches and release/archive tags against deletion and rewriting. Never move a published tag or reset a stable branch. Prepare a reviewed forward recovery from the current target. Check data compatibility and backup readiness first. Never replace newer application data to roll back code. Git backups preserve source history only. Keep credentials, databases, personal information, sensitive operational details, exports and secrets out of Git, issues, logs, screenshots, releases and PRs.

## FORGE deployment boundaries

- Start Pages and default-repository work from current `origin/main` and target `main`. This publishes the historical static site at the repository root. It is not a backup of the server workspace.
- For live FORGE changes, start from current `origin/pi-production` and target `pi-production`. The histories diverge. Never merge the two branches into one another. Consult the default branch instructions even when working on older branches.
- The Pi polls only `pi-production` about once per minute. It extracts changed commits before checking for a higher version. Bundle server documentation with an approved application release to avoid repeated extraction. Keep the browser version and version.json aligned for application releases. Verify the running release path, health, version, updater result and relevant clients. A higher compatible version and separate approval are required for a forward code recovery.
- Run server tests in an isolated checkout with synthetic fixtures using `python3 -m unittest discover -s server -v`. Protect SQLite revisions, pairing, private connectivity, kiosk, Link, backups and read-only integrations. Preserve independently installed updater and service configuration. Do not migrate, reprovision or restart infrastructure as routine repository work.
- Mini firmware, renderer and OTA offers have separate approvals. Preserve staged Mini work on `forge-weather-v0.7.5` and the proposal on `forge-core-health-v0.8.0`. Do not promote either implicitly. Check actual device status and verify compatibility before separately authorized recovery. A source checkpoint alone does not prove firmware equivalence.
