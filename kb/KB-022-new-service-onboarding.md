---
id: KB-022
title: Onboard a new service to the platform
category: kubernetes
tags: [onboarding, new service, namespace, create, platform, deploy, golden path]
---
New services start from the service template, which sets up a namespace, CI
pipeline, dashboards and alerts.

## Resolution
1. Create the service from the template:
   `acmectl service create --name <name> --team <team>`
2. This opens a pull request against the platform config repository that
   creates the namespace, quota and RBAC groups (see KB-002).
3. Once merged, the first pipeline run deploys to staging.
4. Production promotion needs a passing staging deploy and an owner on call.
