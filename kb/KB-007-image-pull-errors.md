---
id: KB-007
title: Pods stuck in ImagePullBackOff or ErrImagePull
category: kubernetes
tags: [kubernetes, image, imagepullbackoff, errimagepull, registry, pod, deploy, tag]
---
The node could not pull the container image. The cause is almost always a wrong
tag, a missing image, or a registry permission problem.

## Symptoms
- Pod status `ImagePullBackOff` or `ErrImagePull`.
- Events show `manifest unknown`, `not found` or `unauthorized`.

## Resolution
1. Read the exact error in the pod events:
   `kubectl describe pod <pod> -n <namespace>`
2. `manifest unknown` / `not found`: confirm the tag exists:
   `acmectl registry tags --repo <repo>`
3. `unauthorized`: the namespace's pull secret is missing or expired; re-sync it:
   `acmectl k8s sync-pull-secret -n <namespace>`
4. Prefer immutable digests over the `latest` tag in deployments.
