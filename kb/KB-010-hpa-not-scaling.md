---
id: KB-010
title: Horizontal Pod Autoscaler is not scaling
category: kubernetes
tags: [kubernetes, hpa, autoscaling, scale, replicas, metrics, cpu]
---
The HPA needs resource requests on every container and working metrics.

## Symptoms
- `kubectl get hpa` shows `<unknown>/70%` for targets.
- Replicas stay at the minimum under load.

## Resolution
1. Inspect the HPA status and events:
   `kubectl describe hpa <name> -n <namespace>`
2. `<unknown>` targets: a container has no CPU `requests`; add them.
3. Already at `maxReplicas`: raise it, and check the namespace quota (KB-009).
4. Scaling on custom metrics needs the metric to exist in the metrics backend
   (see KB-021).
