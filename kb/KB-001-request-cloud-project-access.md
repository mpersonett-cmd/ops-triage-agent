---
id: KB-001
title: Request access to a cloud project
category: access
tags: [access, iam, permissions, project, role, onboarding]
---
Access to Acme Cloud projects is granted to **groups**, never to individual users.
Each project has three standard groups: `viewer`, `developer` and `admin`.

## Symptoms
- `PERMISSION_DENIED` or "403 Forbidden" when using the console or CLI.
- A new team member cannot see a project their team uses.

## Resolution
1. Find the group that owns the access you need:
   `acmectl iam groups list --project <project>`
2. Request membership through the self-service portal (Access > Request group).
   The group owner approves; most requests are approved within one business day.
3. After approval, refresh your credentials:
   `acmectl auth login`
4. Confirm the binding took effect:
   `acmectl iam whoami --project <project>`

## Notes
- `admin` membership expires after 8 hours and requires a ticket reference.
- The platform team cannot approve access to projects it does not own; ask the
  project's group owner.
