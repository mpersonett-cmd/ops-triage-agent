---
id: KB-020
title: What the platform team supports and when to escalate
category: other
tags: [scope, escalate, on-call, incident, outage, page, sev1, support, helpdesk]
---
The platform team supports shared infrastructure: cloud access, CI/CD,
Kubernetes clusters, Terraform modules, networking, managed databases and
observability.

## Not supported here
- Laptops, email, VPN clients, office equipment: IT Service Desk.
- Payroll, leave, benefits: People team.
- Bugs inside an application: the team that owns the service.
- Vendor contracts and licences: Procurement.

## Escalate immediately (page on-call)
- Production is down or degraded for customers.
- Many teams are affected by the same platform failure.
- A credential or customer data is exposed (also see KB-003).
- Data loss is ongoing.

Use `/page platform-oncall` in chat, or the "Page on-call" button in the
incident tool, and keep posting updates in the incident channel.
