---
title: ledger
type: note
permalink: cronicle/ledger
cronicle_id: 9a0e2d4c-0000-4000-8000-00000000000a
---

# Cronicle ledger

The block below is authoritative.

```json cronicle-handoff
{
 "format": "cronicle-handoff",
 "schema_version": 1,
 "exported_at": "2099-01-05T12:00:00+00:00",
 "source": {
  "tier": "conversational",
  "host": "chatgpt"
 },
 "tasks": [
  {
   "uuid": "7b1e0c3a-1111-4a8e-9c0d-000000000001",
   "description": "Synthetic shelf install",
   "status": "pending",
   "due": "20990110T170000Z",
   "project": "studio"
  },
  {
   "uuid": "7b1e0c3a-1111-4a8e-9c0d-000000000002",
   "description": "Synthetic withdrawn audit",
   "status": "pending",
   "project": "audit"
  },
  {
   "uuid": "7b1e0c3a-1111-4a8e-9c0d-000000000003",
   "description": "Synthetic wall measurement",
   "status": "completed",
   "project": "studio"
  }
 ],
 "records": [
  {
   "kind": "task",
   "id": "7b1e0c3a-1111-4a8e-9c0d-000000000001",
   "data": {
    "id": "7b1e0c3a-1111-4a8e-9c0d-000000000001",
    "commitment": {
     "state": "accepted",
     "counterparty": "Example Client"
    }
   }
  },
  {
   "kind": "task",
   "id": "7b1e0c3a-1111-4a8e-9c0d-000000000002",
   "data": {
    "id": "7b1e0c3a-1111-4a8e-9c0d-000000000002",
    "commitment": {
     "state": "withdrawn",
     "counterparty": "Example Auditor",
     "compensation": {
      "amount_minor": 20000,
      "currency": "USD"
     }
    }
   }
  }
 ],
 "intervals": [
  {
   "id": "iv-1",
   "task": "7b1e0c3a-1111-4a8e-9c0d-000000000003",
   "start": "20990101T100000Z",
   "end": "20990101T104500Z",
   "start_source": "measured",
   "end_source": "measured",
   "tags": [
    "Synthetic wall measurement"
   ]
  }
 ],
 "manifest": {
  "counts": {
   "tasks": 3,
   "task": 2,
   "intervals": 1
  },
  "ids": {
   "tasks": [
    "7b1e0c3a-1111-4a8e-9c0d-000000000001",
    "7b1e0c3a-1111-4a8e-9c0d-000000000002",
    "7b1e0c3a-1111-4a8e-9c0d-000000000003"
   ],
   "task": [
    "7b1e0c3a-1111-4a8e-9c0d-000000000001",
    "7b1e0c3a-1111-4a8e-9c0d-000000000002"
   ],
   "intervals": [
    "iv-1"
   ]
  }
 },
 "not_included": []
}
```
