---
id: KB-011
title: Terraform state is locked
category: terraform
tags: [terraform, state, lock, locked, plan, apply, pipeline]
---
State is locked while a plan or apply runs. A lock left behind by a cancelled
job blocks every later run on the same workspace.

## Symptoms
- `Error acquiring the state lock` with a lock ID and the job that holds it.

## Resolution
1. Check whether the job that holds the lock is still running. If it is, wait.
2. If that job was cancelled or crashed, release the lock from the same
   directory and workspace:
   `terraform force-unlock <lock-id>`
3. Re-run the plan before any apply:
   `terraform plan`

## Notes
- Never force-unlock a lock held by a job that is still applying; you can
  corrupt state. If unsure, ask in #platform-help.
