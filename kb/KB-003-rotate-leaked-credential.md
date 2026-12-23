---
id: KB-003
title: A credential was exposed - rotate it now
category: access
tags: [security, secret, token, leaked, exposed, rotate, credential, password, key]
---
Treat any credential pasted into chat, a ticket, a log or a public repository as
compromised, even if the message was deleted.

## Resolution
1. Revoke or rotate the credential immediately at its source (identity portal,
   the CI secret store, or the database admin console).
2. For service account keys:
   `acmectl iam keys rotate --service-account <name>`
3. Update the consumers (CI secret, Kubernetes secret) with the new value.
4. Tell the security on-call in #security-incidents what was exposed and where.
   Do not paste the secret again when reporting it.
5. Check the audit log for use of the old credential:
   `acmectl audit search --principal <name> --since 24h`

## Notes
- The platform team will never ask you for a password, token or key.
