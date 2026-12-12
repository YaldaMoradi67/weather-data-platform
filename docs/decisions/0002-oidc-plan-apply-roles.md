# 0002 – GitHub OIDC with separate plan and apply roles

**Status:** accepted

## Context
The pipeline needs AWS access. Long-lived access keys stored as GitHub secrets can leak and have to be rotated by hand.

## Decision
GitHub Actions gets short-lived credentials through OpenID Connect (OIDC). There are two roles, and the trust policy of each checks the `sub` claim of the GitHub token:

| Role | Who can assume it | Permissions |
|---|---|---|
| `weather-github-plan` | Pull request jobs of this repository only | `ReadOnlyAccess` + read/write on the state files (needed for the lock file) |
| `weather-github-apply` | Jobs running in the `dev` or `prod` GitHub environment only | `PowerUserAccess` + IAM actions limited to roles named `weather-*` |

`prod` is a protected GitHub environment with a required reviewer, so the apply role can only reach prod after approval.

## Consequences
- No AWS keys are stored anywhere.
- A pull request, including a malicious change in one, can only read, never change, infrastructure.
- The apply role is still broad. A permissions boundary would be the next step.
- Pull requests from forks do not get an OIDC token, so they get no plan. That's fine for a personal repository.
