---
id: KB-017
title: Request a new managed Postgres database
category: database
tags: [database, postgres, postgresql, new, provision, create, terraform module]
---
Managed Postgres is provisioned with the `acme-postgres` Terraform module in your
team's infrastructure repository.

## Resolution
1. Add a module block using `acme-postgres` with `name`, `tier` and `owner_team`.
2. Open a pull request; the plan shows the instance, a default database and a
   secret with the connection string.
3. After apply, the connection string is synced to your namespace as a
   Kubernetes secret named `<name>-db`.
4. Start on the `small` tier; resizing later takes a few minutes of downtime.
