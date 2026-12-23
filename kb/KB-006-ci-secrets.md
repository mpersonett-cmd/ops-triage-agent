---
id: KB-006
title: Add or update a secret used by CI
category: ci
tags: [ci, secret, variable, environment, credential, pipeline]
---
CI secrets live in the CI secret store and are injected as environment
variables. Never commit secrets to the repository.

## Resolution
1. Add the secret at the project level:
   `acmectl ci secrets set --project <project> --name <NAME>`
   The command prompts for the value so it never lands in shell history.
2. Reference it in the pipeline as `$NAME`; mark it `masked` so logs hide it.
3. Protected branches only see secrets marked `protected`.
4. To rotate, run the same command again; running pipelines keep the old value.

## Notes
- If a secret was printed in a job log, rotate it (see KB-003).
