from pydantic import BaseModel, Field


class OrderLine(BaseModel):
    menu_item_id: int
    quantity: int = Field(ge=1, le=10)


class OrderIn(BaseModel):
    counter_id: int
    phone: str = Field(pattern=r"^[6-9]\d{9}$")
    otp: str = Field(min_length=6, max_length=6)
    lines: list[OrderLine] = Field(min_length=1)


class TokenOut(BaseModel):
    token_id: int
    number: int
    counter_id: int
    eta_minutes: float | None
