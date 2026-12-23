---
id: KB-016
title: Allow outbound traffic to an external service
category: networking
tags: [egress, firewall, allowlist, outbound, static ip, nat, partner, networking, connection timeout]
---
Workloads reach the internet through NAT gateways with fixed egress IPs.
Outbound traffic to new destinations on non-standard ports needs a firewall rule.

## Resolution
1. Test from inside the cluster to confirm it is a network block:
   `curl -sv --max-time 5 https://<host>`
2. If the partner needs to allowlist us, give them the egress IPs listed on the
   Networking > Egress page.
3. For ports other than 80/443, open an egress rule request with destination,
   port and justification.
