---
id: KB-009
title: Request more CPU or memory quota for a namespace
category: kubernetes
tags: [kubernetes, quota, resourcequota, cpu, memory, limit, exceeded, capacity]
---
Every namespace has a ResourceQuota. When it is full, new pods are rejected.

## Symptoms
- `exceeded quota: compute-resources, requested: limits.memory=...`
- A deployment scales up but new pods never appear.

## Resolution
1. See current usage against the quota:
   `kubectl describe resourcequota -n <namespace>`
2. Right-size first: most workloads request far more than they use. Compare
   requests with actual usage on the namespace dashboard.
3. If you still need more, open a quota increase request with the new numbers
   and a short justification. Increases up to 2x are approved by the platform
   team within two business days; larger ones go to capacity review.
