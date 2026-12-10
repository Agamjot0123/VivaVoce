/** Real content from the seeded sample project (campus-canteen-queue), used by the landing-page mocks. */
export const SAMPLE_FILE = "backend/app/queue/service.py";
export const SAMPLE_HL: [number, number] = [31, 37];
export const SAMPLE_CODE = `def assign_token(order: Order, db: Session) -> Token:
    """Give the order the next token number for its counter."""
    ...
    last = db.execute(
        select(Token)
        .where(Token.counter_id == order.counter_id)
        .order_by(Token.number.desc())
        .limit(1)
        .with_for_update()
    ).scalar_one_or_none()
    number = 1 if last is None else last.number + 1`.split("\n");
// display line numbers: the "..." line stands for the elided docstring body
export const SAMPLE_LINES = [24, 25, null, 31, 32, 33, 34, 35, 36, 37, 38] as const;

export const SAMPLE_QUESTIONS = [
  { category: "Design", tone: "primary", text: "Why does assign_token lock the latest token row instead of using a Redis counter?", source: "service.py · L24–42" },
  { category: "Walkthrough", tone: "info", text: "Walk me through what Board.tsx does when the SSE connection drops.", source: "Board.tsx · L12–48" },
  { category: "Trade-off", tone: "warning", text: "Why did you choose Server-Sent Events rather than WebSockets for the token board?", source: "Report §3.1" },
  { category: "Failure", tone: "danger", text: "What does estimate_wait return for a counter where only 2 orders have been served so far?", source: "wait.py · L8–30" },
  { category: "Design", tone: "primary", text: "Why can students place an order without logging in, and what stops abuse?", source: "Report §2" },
  { category: "Failure", tone: "danger", text: "What happens to an open token board if Redis restarts while token_events is streaming?", source: "events.py · L15–41" },
] as const;

export const FILES_READ = [
  "backend/app/queue/service.py", "backend/app/queue/wait.py", "backend/app/routes/orders.py",
  "backend/app/limits.py", "backend/app/events.py", "frontend/src/Board.tsx", "docs/report.pdf",
];
