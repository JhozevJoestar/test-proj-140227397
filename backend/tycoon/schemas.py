from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Identifier = Annotated[int, Field(gt=0)]
Quantity = Annotated[int, Field(gt=0, le=4000)]
Amount = Annotated[Decimal, Field(gt=0, le=1_000_000_000, max_digits=12, decimal_places=2)]
Price = Annotated[Decimal, Field(ge=1, le=10000, max_digits=7, decimal_places=2)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Kind = Literal["buy", "sell", "expense", "withdraw", "expand", "auto_buy", "transfer"]
Source = Literal["manual", "automatic"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Trade(Input):
    shop_id: Identifier
    product_id: Identifier
    quantity: Quantity


class Item(Input):
    price: Price
    active: bool


class RuleInput(Input):
    minimum: Quantity
    quantity: Quantity
    maximum: Amount
    active: bool


class Cash(Input):
    shop_id: Identifier
    amount: Amount


class Transfer(Cash):
    target_id: Identifier


class Simulation(Input):
    days: Literal[1, 7, 30, 90]


class Named(Input):
    name: Name
