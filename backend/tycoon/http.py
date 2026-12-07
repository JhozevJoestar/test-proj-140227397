import base64
import binascii
import hmac
import json
import os
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import queries
from .database import session_dependency
from .economy import Economy
from .models import Game
from .schemas import Cash, Item, Kind, Named, RuleInput, Simulation, Source, Trade, Transfer

app = FastAPI(title="От ларька до торговой сети", docs_url="/api/docs",
              redoc_url=None, openapi_url="/api/openapi.json")
DB = Annotated[Session, Depends(session_dependency)]
Key = Annotated[UUID, Header(alias="Idempotency-Key")]
ShopId = Annotated[int, Query(gt=0)]
Page = Annotated[int, Query(ge=1, le=100000)]
Limit = Annotated[int, Query(ge=1, le=100)]


def response(payload):
    return JSONResponse(jsonable_encoder(payload, custom_encoder={Decimal: str}))


@app.middleware("http")
async def access(request: Request, call_next):
    password = os.getenv("GAME_PASSWORD", "")
    if password and request.url.path.startswith("/api/") and request.url.path != "/api/health":
        authorization = request.headers.get("authorization", "")
        scheme, _, encoded = authorization.partition(" ")
        supplied = b""
        if scheme.lower() == "basic":
            try:
                supplied = base64.b64decode(encoded, validate=True)
            except (ValueError, binascii.Error):
                pass
        expected = ("owner:" + password).encode()
        if not hmac.compare_digest(supplied, expected):
            headers = {"Cache-Control": "no-store"}
            if request.headers.get("x-game-client") != "1":
                headers["WWW-Authenticate"] = 'Basic realm="Retail Tycoon", charset="UTF-8"'
            return JSONResponse({"detail": "Проверьте пароль владельца."}, status_code=401, headers=headers)
    result = await call_next(request)
    result.headers["Cache-Control"] = "no-store"
    return result


@app.exception_handler(RequestValidationError)
async def validation_error(_request, error):
    fields = ", ".join(str(item["loc"][-1]) for item in error.errors())
    return JSONResponse({"detail": f"Проверьте значения полей: {fields}."}, status_code=422)


@app.exception_handler(SQLAlchemyError)
async def database_error(_request, _error):
    return JSONResponse({"detail": "База данных недоступна или операция не завершилась. Повторите запрос."},
                        status_code=503)


def command(db, key, scope, payload, action):
    signature = json.dumps([scope, payload], sort_keys=True, ensure_ascii=False)
    with db.begin():
        economy = Economy(db)
        return economy.once(str(key), signature, lambda: action(economy))


@app.get("/api/health")
def health(db: DB):
    if not db.scalar(select(Game.id).where(Game.id == 1)):
        raise HTTPException(503, "Миграции ещё не применены.")
    return {"status": "ok"}


@app.get("/api/state")
def state(db: DB):
    return response(queries.snapshot(db))


@app.post("/api/trades/{side}")
def trade(side: Literal["buy", "sell"], body: Trade, key: Key, db: DB):
    data = body.model_dump(mode="json")
    return command(db, key, side, data, lambda e: (
        e.buy if side == "buy" else e.sell
    )(body.shop_id, body.product_id, body.quantity))


@app.put("/api/shops/{shop}/products/{product}")
def update_item(shop: int, product: int, body: Item, key: Key, db: DB):
    return command(db, key, ["item", shop, product], body.model_dump(mode="json"),
                   lambda e: e.update_item(shop, product, body.price, body.active))


@app.put("/api/shops/{shop}/rules/{product}")
def rule(shop: int, product: int, body: RuleInput, key: Key, db: DB):
    return command(db, key, ["rule", shop, product], body.model_dump(mode="json"),
                   lambda e: e.set_rule(shop, product, **body.model_dump()))


@app.post("/api/simulate")
def simulate(body: Simulation, key: Key, db: DB):
    return command(db, key, "simulate", body.days, lambda e: e.simulate(body.days))


@app.post("/api/withdraw")
def withdraw(body: Cash, key: Key, db: DB):
    return command(db, key, "withdraw", body.model_dump(mode="json"),
                   lambda e: e.withdraw(body.shop_id, body.amount))


@app.post("/api/transfer")
def transfer(body: Transfer, key: Key, db: DB):
    return command(db, key, "transfer", body.model_dump(mode="json"),
                   lambda e: e.transfer(body.shop_id, body.target_id, body.amount))


@app.post("/api/upgrade")
def upgrade(key: Key, db: DB):
    return command(db, key, "upgrade", None, lambda e: e.upgrade())


@app.post("/api/branches", status_code=201)
def branch(body: Named, key: Key, db: DB):
    return command(db, key, "branch", body.name, lambda e: e.branch(body.name))


@app.post("/api/shops/{shop}/adaptation/reset")
def reset(shop: int, key: Key, db: DB):
    return command(db, key, ["reset", shop], None, lambda e: e.reset_demand(shop))


@app.put("/api/player")
def rename(body: Named, key: Key, db: DB):
    def update(economy):
        economy.player.name = body.name

    return command(db, key, "rename", body.name, update)


@app.get("/api/history")
def history(db: DB, shop: Annotated[int | None, Query(gt=0)] = None, kind: Kind | None = None,
            source: Source | None = None, search: Annotated[str, Query(max_length=80)] = "",
            sort: Literal["time", "amount", "type"] = "time",
            order: Literal["asc", "desc"] = "desc", page: Page = 1, limit: Limit = 25):
    return response(queries.history(db, shop, kind, source, search.strip(), sort, order, page, limit))


@app.get("/api/automation")
def automation(db: DB, shop: ShopId):
    return response(queries.automation(db, shop))


@app.get("/api/adaptation")
def adaptation(db: DB, shop: ShopId, product: Annotated[int, Query(gt=0)],
               page: Page = 1, limit: Limit = 30):
    return response(queries.adaptation(db, shop, product, page, limit))


@app.get("/api/reconcile")
def reconcile(db: DB):
    return response(queries.reconcile(db))
