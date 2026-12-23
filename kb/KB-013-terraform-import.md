---
id: KB-013
title: Bring an existing resource under Terraform
category: terraform
tags: [terraform, import, existing, already exists, conflict, 409, adopt]
---
If something was created by hand, Terraform fails with "already exists".
Import it instead of deleting and recreating it.

## Resolution
1. Write the resource block in code first, matching the real settings.
2. Add an `import` block with the resource address and the provider's ID, then plan:
   `terraform plan`
3. The plan should show `import` and no changes. Adjust the code until it does.
4. Apply, then remove the `import` block in a later change.
