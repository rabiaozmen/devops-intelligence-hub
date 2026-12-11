# GitHub Actions workflow failures

A workflow fails when any job or step exits with a non-zero code.

## Common causes
- Missing or expired secrets (for example API tokens) referenced as `${{ secrets.NAME }}`.
- Dependency installation fails because of a version conflict or a network problem.
- Tests fail because a service they need (such as a database) is not started in the workflow.
- The runner image changed and a tool is no longer preinstalled.

## How to fix
1. Open the failed run and read the log of the first failing step.
2. Check that every secret used in the workflow exists in the repository settings.
3. Pin dependency versions to avoid surprise upgrades.
4. Use `services:` in the job to start databases needed by tests.
