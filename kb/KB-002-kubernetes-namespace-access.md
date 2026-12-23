---
id: KB-002
title: Kubernetes namespace access and RBAC
category: access
tags: [kubernetes, rbac, namespace, forbidden, kubectl, access]
---
Each team namespace on the shared clusters has a `<team>-edit` and `<team>-view`
role, bound to the matching identity group.

## Symptoms
- `Error from server (Forbidden): pods is forbidden: User ... cannot list resource "pods"`.
- `kubectl` works in one namespace but not another.

## Resolution
1. Check which permissions you actually have:
   `kubectl auth can-i --list -n <namespace>`
2. Make sure you are pointed at the right cluster and namespace:
   `kubectl config current-context`
3. If you are missing the role, request the `<team>-edit` group (see KB-001).
4. Refresh cluster credentials after the group change:
   `acmectl k8s credentials --cluster <cluster>`

## Notes
- Cluster-admin is never granted to individuals. Use a break-glass request
  through on-call if production is impaired.
