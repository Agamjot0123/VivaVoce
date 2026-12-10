# Architecture notes

- **Tokens:** `assign_token()` locks the last token row for a counter (`SELECT ... FOR UPDATE`) and inserts
  `last + 1` in the same transaction. We considered a Redis `INCR` counter, but then the token and the order
  could disagree if the database insert failed after the increment.
- **Live board:** Server-Sent Events, not WebSockets. The board only receives updates; SSE reconnects
  automatically and works through the college proxy.
- **ETA:** moving average of the last 20 service times per counter. With fewer than 20 orders (opening time)
  the estimate is unreliable.
- **Abuse control:** 3 open orders per phone number, enforced in `limits.py`, returns HTTP 429.
