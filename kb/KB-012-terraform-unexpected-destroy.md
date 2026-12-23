---
id: KB-012
title: Terraform plan wants to destroy resources unexpectedly
category: terraform
tags: [terraform, plan, destroy, replace, recreate, drift, moved, refactor]
---
A plan that destroys or replaces resources you did not mean to touch is a stop
sign. Do not apply it.

## Common causes
- A resource or module was renamed without a `moved` block.
- A provider upgrade changed a default value.
- Someone changed the resource by hand (drift).

## Resolution
1. Read which attribute forces replacement (marked `# forces replacement`).
2. For renames, add a `moved` block so Terraform keeps the existing object.
3. For drift, decide whether code or reality is right, then update the code or
   re-apply deliberately.
4. Ask for a second reviewer on any plan with destroys in production.
