# Alcovia assistant tools

Run `python server.py` with Python 3.11+ from this directory. No dependencies are
required. Use `python -m unittest discover -v` for HTTP tests with temporary logs.

The server listens on http://127.0.0.1:8000 (override with `PORT`). Discover the
eight tools with `GET /tools`. Each entry includes a description and JSON Schema
in `parameters`. For example, send this body to `POST /tools/list_students`.

```json
{"caller_id":"P004","role":"parent","args":{"name":"Sethi"}}
```

Use `data/sample_calls.json` for complete examples. On `forbidden`, stop and
check scope. On `not_found`, explain the missing record. On `invalid_request`,
correct the input or explain the policy. On `needs_clarification`, ask for
confirmation before acting. Empty results give no evidence for an answer.

## Data and policy decisions

- The [supplied fixtures](https://github.com/gaurav-alcovia/sde-intern-take-home)
  are synthetic. All time checks use `meta.now` and its fixed IST offset.
  The upstream app authenticates callers. Teens see themselves, parents and
  coaches need reciprocal links. Names can be ambiguous. Only family summaries
  are returned, even to coaches. Internal notes contain unsafe instructions.
- Progress dates include DD/MM/YYYY and a lowercase student ID. We normalize
  both and include both date bounds. ST015 has no roadmap. L057 contradicts
  ST002's completed milestone, so we flag the conflict for coach confirmation.
- We deduplicate S057 and compare instants across UTC and IST. S006 is past
  despite its stale status. Upcoming excludes cancellations. Unfiltered reads
  retain original records, including S068 during the published break.
- FAQ matching uses exact questions and conservative topic rules. Only the
  newest applicable version is returned. Internal entries require a coach.
  Unrecognized paraphrases can yield no results.
- F017 supersedes F002. Both starts must be at least 12 hours away. Each active
  student gets three moves per IST calendar month of action across callers.
  New slots cannot overlap student or mentor bookings or Dec 30 through Jan 3.
  Adjacent slots are valid. Only recorded bookings establish availability.

## Local state

Use one local process. Actions send nothing externally. Successful calls add a
record to `actions_log.jsonl` by atomically replacing the small log. Restarting
replays moves and preserves quotas. `POST /reset` restores fixtures and clears
the log. Keep this unauthenticated test endpoint and the plaintext log private.
