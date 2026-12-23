---
id: KB-021
title: Find logs, metrics and dashboards for a service
category: observability
tags: [observability, logs, metrics, dashboard, grafana, alert, monitoring, traces]
---
Logs, metrics and traces for every namespace are collected automatically.

## Resolution
1. Logs: open the log explorer and filter by `namespace` and `app` labels.
   From a terminal:
   `kubectl logs -l app=<app> -n <namespace> --since=1h`
2. Metrics: the "Service overview" dashboard is generated for every namespace.
3. Custom metrics: expose a `/metrics` endpoint and add the `acme.example/scrape: "true"`
   annotation to the pod.
4. Alerts: define them as code in your service repository under `alerts/`;
   they route to your team's pager, not the platform team's.
