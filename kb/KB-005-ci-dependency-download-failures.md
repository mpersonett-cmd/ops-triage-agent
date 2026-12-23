---
id: KB-005
title: CI fails downloading dependencies or the build cache
category: ci
tags: [ci, cache, dependency, download, timeout, flaky, npm, pip, artifact, mirror]
---
Builds pull packages through the internal artifact mirror. Intermittent
download failures are usually a stale cache or a package missing from the mirror.

## Symptoms
- `ETIMEDOUT`, `connection reset` or `404` while installing packages in CI.
- The build passes locally but fails in CI.

## Resolution
1. Retry once; a single transient failure is not worth investigating.
2. Clear the pipeline cache for the branch:
   `acmectl ci cache clear --project <project> --branch <branch>`
3. Make sure the package manager points at the mirror (`ACME_MIRROR_URL`), not the
   public registry.
4. If a package is missing from the mirror, request it through the
   "Add package to mirror" form; approval is automatic for packages with an OSI licence.
