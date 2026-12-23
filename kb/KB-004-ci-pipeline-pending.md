---
id: KB-004
title: CI pipeline stuck in pending or queued
category: ci
tags: [ci, pipeline, pending, queued, runner, build, stuck]
---
Pipelines run on shared autoscaling runners. A job that stays "pending" usually
means no runner matches its tags, or the runner pool is at capacity.

## Symptoms
- Job shows "pending" or "waiting for a runner" for more than 10 minutes.
- Only jobs with a specific tag (for example `gpu` or `arm64`) are stuck.

## Resolution
1. Check the job's `tags:`; a typo (for example `arm` instead of `arm64`) leaves the job
   unscheduled forever.
2. Check runner pool status on the CI status page (CI > Runners).
3. Cancel and retry the job once the tag is fixed:
   `acmectl ci retry --pipeline <pipeline-id>`
4. If every pipeline in the organisation is pending, that is a platform incident;
   escalate to on-call (see KB-020).
