---
id: KB-018
title: Database refuses connections - too many clients
category: database
tags: [database, postgres, connections, pool, too many clients, max_connections, pgbouncer]
---
Each tier has a fixed `max_connections`. Applications that open a connection per
request run out quickly under load.

## Symptoms
- `FATAL: sorry, too many clients already` or `remaining connection slots are reserved`.

## Resolution
1. Count current connections by application:
   `psql -c "select application_name, count(*) from pg_stat_activity group by 1"`
2. Use the managed connection pooler endpoint (`<name>-pooler`) instead of the
   direct endpoint.
3. Set a pool size in the application; 10 per replica is a sane start.
4. If the pooler is already in use and the database is saturated, request a
   larger tier.
