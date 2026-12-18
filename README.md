# Alcovia assistant tools

Run `python server.py` with Python 3.11+ at the repo root. No installation is needed.
Run `python -m unittest discover -v` for HTTP tests using temporary logs.

The service listens at http://127.0.0.1:8000 (override with `PORT`). Use
`GET /tools` for descriptions and argument schemas. Send this JSON body to
`POST /tools/list_students` or see [all eight examples](data/sample_calls.json).

```json
{"caller_id":"P004","role":"parent","args":{"name":"Sethi"}}
```

On `forbidden`, stop. On `not_found`, report the missing record. For
`invalid_request`, correct the input or explain the refusal. For
`needs_clarification`, ask which student or have a coach resolve conflicting data.

## Decisions from the [synthetic fixtures](https://github.com/gaurav-alcovia/sde-intern-take-home)

- The upstream app authenticates the caller. Teens see themselves. Parents and
  coaches need reciprocal links. Names can match multiple students. Sessions
  expose only family summaries. Internal notes include unsafe instructions.
- Progress dates use two formats and one student ID is lowercase. We normalize
  both and include both date bounds. ST015 lacks a roadmap. Newer log L057
  disputes ST002's completed milestone. We flag explicit conflicts for review.
- We use only `meta.now`, compare UTC and IST instants, deduplicate S057 and
  count stale S006 as past. Upcoming excludes cancellations and flags S068
  during winter break. Unfiltered reads retain the booking so it can be moved.
- FAQ search prefers exact questions, then specific topics. It can miss
  paraphrases. Only coaches see internal policies. Newest versions win,
  including F018 for refunds and F017 for rescheduling.
- Both starts need 12 hours' notice. Each active student gets three moves per
  IST calendar month of action across callers. New slots must avoid Dec 30
  through Jan 3 and recorded student or mentor bookings. Adjacent slots work.

## Local state and recovery

Use one local process. Actions send nothing externally. Each success adds one
record to the private plaintext `actions_log.jsonl` via atomic replacement.
Startup replays the log. Damage blocks session reads and actions. Preserve the
file for inspection and restore a valid copy before restarting, or explicitly
`POST /reset` to erase all recorded actions and restore fixtures. Keep this
unauthenticated test service local.
