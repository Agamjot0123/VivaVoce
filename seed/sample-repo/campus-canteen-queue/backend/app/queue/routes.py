from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import require_staff, verify_otp
from app.db import get_db
from app.eta import estimate_wait
from app.limits import check_order_limit
from app.models import Order
from app.queue.service import QueueError, assign_token, current_token, order_total, serve_token
from app.realtime import publish_token_served
from app.schemas import OrderIn, TokenOut

router = APIRouter()


@router.post("/orders", response_model=TokenOut, status_code=201)
def place_order(body: OrderIn, db: Session = Depends(get_db)):
    verify_otp(body.phone, body.otp)
    check_order_limit(body.phone, db)
    try:
        total = order_total(db, body.lines)
    except QueueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    order = Order(counter_id=body.counter_id, phone=body.phone, total_paise=total)
    db.add(order)
    db.flush()
    token = assign_token(order, db)
    db.commit()
    return TokenOut(token_id=token.id, number=token.number, counter_id=token.counter_id,
                    eta_minutes=estimate_wait(body.counter_id, db))


@router.get("/tokens/{counter_id}/current")
def get_current_token(counter_id: int, db: Session = Depends(get_db)):
    token = current_token(counter_id, db)
    if token is None:
        return {"counter_id": counter_id, "number": None}
    return {"counter_id": counter_id, "number": token.number,
            "served_at": token.served_at.isoformat()}


@router.post("/tokens/{token_id}/serve")
def serve(token_id: int, db: Session = Depends(get_db), staff=Depends(require_staff)):
    try:
        token = serve_token(token_id, db)
    except QueueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    publish_token_served(token.counter_id, token.number)
    return {"token_id": token.id, "number": token.number, "served_by": staff["sub"]}
