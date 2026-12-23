---
id: KB-019
title: Restore a database from a backup
category: database
tags: [database, backup, restore, point in time, pitr, recovery, deleted data]
---
Managed Postgres keeps 7 days of point-in-time recovery. Restores create a **new**
instance; they never overwrite the running one.

## Resolution
1. Pick the timestamp just before the bad change (UTC).
2. Start the restore:
   `acmectl db restore --instance <name> --to-time <timestamp> --target <new-name>`
3. Verify the data in the new instance, then either copy the rows you need back
   or switch the application to the new instance.

## Notes
- If production data loss is ongoing or customer-facing, page on-call first
  (see KB-020); do not wait for a ticket.
