# campus-canteen-queue

Students at Sample Institute of Technology lose 15–20 minutes of every lunch break standing in the canteen
line. **campus-canteen-queue** lets them order from their phone, get a token number, and watch a live token
board instead of queueing.

## Features
- Order from the menu without creating an account (phone number + OTP).
- Each counter issues sequential token numbers; no two orders ever get the same token.
- A live token board shows the token being served at every counter (Server-Sent Events).
- Staff log in and press "Serve next".
- An estimated wait time per counter, based on recent service times.
- Abuse control: at most 3 open orders per phone number.

## Architecture
A FastAPI backend with PostgreSQL (SQLAlchemy) stores counters, menu items, orders and tokens. Token
assignment happens inside a database transaction that locks the counter's latest token row with
`SELECT ... FOR UPDATE`, so concurrent orders are serialised. When a token is served the backend publishes
an event on Redis pub/sub; every API instance forwards it to connected browsers over Server-Sent Events.
The React frontend has three pages: Order, Board and Staff.

## Run it
    docker compose up -d
    cd backend && uvicorn app.main:app --reload
    cd frontend && npm install && npm run dev
