---
id: KB-008
title: Debug a pod in CrashLoopBackOff
category: kubernetes
tags: [kubernetes, crashloopbackoff, crash, restart, pod, oomkilled, logs, exit code]
---
The container starts and then exits, and Kubernetes keeps restarting it with a
growing back-off. The platform is usually working; the application is not.

## Resolution
1. Read the logs of the previous (crashed) container:
   `kubectl logs <pod> -n <namespace> --previous`
2. Check the exit reason and code:
   `kubectl describe pod <pod> -n <namespace>`
   - `OOMKilled`: raise the memory limit or fix the leak (see KB-009 for quota).
   - Exit code `1` right after start: usually a missing config value or secret.
3. Check that liveness probes are not killing a slow-starting app; add a
   `startupProbe` if start-up takes more than 30 seconds.

## Notes
- Application crashes are owned by the service team. The platform team helps
  when the evidence points at the node, network or cluster.
