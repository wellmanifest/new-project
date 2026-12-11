# AI Agent Note (`ticket-515`)

- **Authorization**: `SESSION_EXECUTION_AUTHORIZATION` (owner instruction "wykonaj", 2026-12-11, to fix the terminal owner release blocker discovered during ticket-297 cleanup).
- **Scope**: `scripts/terminal_lease_release.py` and `tests/terminal_lease_release_test.py`.
- **Boundary**: implementation, tests, commit, push and pull request only; independent Validator owns approval and merge. No lease normalization, worktree removal or publication bypass.
