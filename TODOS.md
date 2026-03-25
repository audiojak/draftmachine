# TODOS

## --from flag (send-as alias support)

**What:** Add a `--from alias@yourdomain.com` flag to specify which Gmail send-as alias to use as the draft's From address.

**Why:** Gmail accounts with custom domain aliases or multiple email addresses set as "Send as" addresses will create drafts with the primary account email, not the alias. Work outreach use case requires the work address as sender.

**Pros:** Unblocks professional use cases (custom domain Gmail, Google Workspace accounts).

**Cons:** Requires an additional Gmail API call (`users.settings.sendAs.list`) and a new flag. Need to validate the alias actually exists for the authenticated user.

**Context:** V1 accepts Gmail's default sender. The `--from` flag would query the user's configured send-as aliases via `gmail.users.settings.sendAs.list`, validate the provided address is in that list, and set the `From` header in the MIME message before draft creation.

**Where to start:** `gmail.py` — add a `get_send_as_addresses(service)` function. `cli.py` — add `--from` option to the `send` command.

**Depends on:** V1 shipped and working end-to-end.

## --rate-limit flag (proactive throttling for large lists)

**What:** Add `--rate-limit=N` to throttle draft creation to N per second (default: no limit).

**Why:** For lists >500 rows, sequential API calls may hit Gmail's per-minute user rate limits. Exponential backoff handles 429s reactively, but proactive throttling prevents them.

**Pros:** Makes the tool reliable for large lists without relying on error recovery.

**Cons:** Adds a flag and a `time.sleep()` between calls. Slows down small runs unnecessarily if always on.

**Context:** Gmail API quota units: ~10 per `drafts.create`, 250 units/second per user, 1B/day per project. For most use cases (<200 rows) there's no issue. The risk is burst rate limits for large lists.

**Where to start:** `cli.py` — add `--rate-limit` option. `gmail.py` — add `time.sleep(1/rate_limit)` between draft creations in Pass 2.

**Depends on:** V1 shipped and working end-to-end.

