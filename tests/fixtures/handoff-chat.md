# Cronicle handoff

Synthetic example of a handoff a chat-tier assistant produces by hand.

- Exported: 2099-01-01T20:00:00+00:00 from chat (conversational tier)
- Open commitments: 1
  - Synthetic paid session · Example Client · due 2099-01-02 · accepted ·
    Two-hour synthetic review · 150.00 USD · 120–150 min ·
    restrictions: No substantive assistance
- Tasks: 2 · Records: 1
- Not included: timewarrior_intervals

```json cronicle-handoff
{
  "format": "cronicle-handoff",
  "schema_version": 1,
  "exported_at": "2099-01-01T20:00:00+00:00",
  "source": {"tier": "conversational", "host": "chat"},
  "tasks": [
    {"uuid": "6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f01", "description": "Synthetic paid session",
     "status": "pending", "entry": "20990101T190000Z", "due": "20990102T150000Z"},
    {"uuid": "6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f02", "description": "Pack synthetic notes",
     "status": "pending", "entry": "20990101T190500Z",
     "depends": ["6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f01"]}
  ],
  "records": [
    {"kind": "task", "id": "6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f01",
     "data": {"id": "6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f01", "commitment": {
       "state": "accepted", "counterparty": "Example Client", "scope": "Two-hour synthetic review",
       "compensation": {"amount_minor": 15000, "currency": "USD"},
       "estimated_minutes": [120, 150], "restrictions": ["No substantive assistance"]}}}
  ],
  "manifest": {
    "counts": {"tasks": 2, "task": 1},
    "ids": {"tasks": ["6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f01", "6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f02"],
            "task": ["6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f01"]}
  },
  "not_included": ["timewarrior_intervals"]
}
```
