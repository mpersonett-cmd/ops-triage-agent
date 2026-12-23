---
id: KB-014
title: Create or change an internal DNS record
category: networking
tags: [dns, record, cname, domain, hostname, resolve, networking, nxdomain]
---
Internal zones (`*.internal.acme.example`) are managed as code in the
`dns-records` repository. Public zones need a change request.

## Resolution
1. Add or edit the record in the `dns-records` repository and open a pull request.
2. Once merged, records propagate within 5 minutes. Verify with:
   `dig +short <hostname>`
3. `NXDOMAIN` after 15 minutes: check the record is in the right zone file and
   that the pipeline for `dns-records` succeeded.

## Notes
- Public DNS (`acme.example`) changes need a change request and are applied by
  the networking team during business hours.
