# Release readiness, version 2.4

Version 2.4 can ship on Thursday. Two of the three blockers are closed and the third has a workaround. **Billing export is the only item that can still move the date.**

## Status

| Area | Owner | Status | Open bugs |
|---|---|---|---|
| Sign-in | Priya | [Done]{.green} | 0 |
| Billing export | Marcus | [In progress]{.amber} | 3 |
| Mobile layout | Dana | [Blocked]{.red} | 5 |
| Docs | Lee | [Done]{.green} | 1 |

## What changed

- The export job now streams rows, so a 200 MB file no longer needs 2 GB of memory.
- Phone layouts use one column below 640 px.
- Old API keys stop working on March 1. Customers have been told twice.

## How to check the export

```bash
curl -s -H "Authorization: Bearer $TOKEN" \
  "https://api.example.com/v2/export?since=2026-01-01" | head -5
```

See the [release checklist](https://example.com/checklist) for the full steps.

## Open questions

1. Does the mobile fix need a second review?
2. Who tells the two largest customers about the key change?
