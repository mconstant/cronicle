---
title: ledger
type: note
permalink: cronicle/ledger
tags:
- cronicle
---

# Cronicle ledger

Synthetic example of the ledger note a chat assistant keeps in Basic Memory.
Do not edit by hand; the JSON block is authoritative.

- Updated: 2099-01-01T20:00:00+00:00 from chatgpt (conversational tier)
- Open commitments: 1
  - Hang synthetic studio shelves · Example Studio Client · due 2099-01-03 ·
    accepted · install two shelves · 200.00 USD · 90–120 min ·
    restrictions: none
- Campaigns: [[cronicle/campaigns/studio]]

```json cronicle-handoff
{
  "format": "cronicle-handoff",
  "schema_version": 1,
  "exported_at": "2099-01-01T20:00:00+00:00",
  "source": {"tier": "conversational", "host": "chatgpt"},
  "tasks": [
    {"uuid": "7a2d4c1e-5b6f-4a8e-9c0d-1e2f3a4b5c01", "description": "Hang synthetic studio shelves",
     "status": "pending", "due": "20990103T170000Z", "project": "studio"},
    {"uuid": "7a2d4c1e-5b6f-4a8e-9c0d-1e2f3a4b5c02", "description": "Measure synthetic studio wall",
     "status": "completed", "project": "studio",
     "annotations": [{"entry": "20990101T190000Z", "description": "Worked 45 minutes (reported, start unknown)"}]}
  ],
  "records": [
    {"kind": "task", "id": "7a2d4c1e-5b6f-4a8e-9c0d-1e2f3a4b5c01",
     "data": {"id": "7a2d4c1e-5b6f-4a8e-9c0d-1e2f3a4b5c01", "commitment": {
       "state": "accepted", "counterparty": "Example Studio Client", "scope": "install two shelves",
       "compensation": {"amount_minor": 20000, "currency": "USD"},
       "estimated_minutes": [90, 120]}}}
  ],
  "manifest": {
    "counts": {"tasks": 2, "task": 1},
    "ids": {"tasks": ["7a2d4c1e-5b6f-4a8e-9c0d-1e2f3a4b5c01", "7a2d4c1e-5b6f-4a8e-9c0d-1e2f3a4b5c02"],
            "task": ["7a2d4c1e-5b6f-4a8e-9c0d-1e2f3a4b5c01"]}
  },
  "not_included": ["timewarrior_intervals"]
}
```
