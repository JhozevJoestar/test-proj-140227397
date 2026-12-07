"""Initial database and starter game."""

from decimal import Decimal

from alembic import op
from sqlalchemy import literal, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from tycoon.catalog import CATALOG
from tycoon.schema_v1 import AdaptationConfig, Base, Demand, Game, Player, Product, Shop, Stock, START, ZERO

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    Base.metadata.create_all(op.get_bind(), checkfirst=False)
    op.execute(pg_insert(Player.__table__).values(id=1, name="Владелец", personal=ZERO)
               .on_conflict_do_nothing(index_elements=["id"]))
    op.execute(pg_insert(Game.__table__).values(id=1, player_id=1, day=1, tick=0, stage=1)
               .on_conflict_do_nothing(index_elements=["id"]))
    op.execute(pg_insert(AdaptationConfig.__table__).values(id=1, alpha=Decimal("0.25"), minimum=Decimal("0.55"), maximum=Decimal("1.65"))
               .on_conflict_do_nothing(index_elements=["id"]))
    # The first shop uses the generated identity so the sequence already covers it.
    op.execute(pg_insert(Shop.__table__).values(
        game_id=1, name="У дома", balance=START, opening_balance=START, opened_day=1,
    ).on_conflict_do_nothing(index_elements=["game_id", "name"]))
    for name, category, icon, cost, retail, base, tier in CATALOG:
        op.execute(pg_insert(Product.__table__).values(
            name=name, category=category, icon=icon, cost=cost, retail=retail, base=Decimal(base), tier=tier,
        ).on_conflict_do_nothing(index_elements=["name"]))
    opening_stock = select(
        Shop.__table__.c.id, Product.__table__.c.id, literal(0), literal(0), Product.__table__.c.retail,
        literal(True),
    ).select_from(Shop.__table__.join(Product.__table__, literal(True)))
    op.execute(pg_insert(Stock.__table__).from_select(
        ["shop_id", "product_id", "qty", "value", "price", "active"], opening_stock,
        include_defaults=False,
    ).on_conflict_do_nothing())
    opening_demand = select(Stock.__table__.c.shop_id, Stock.__table__.c.product_id,
                            literal(1), literal(1), literal(1), literal(0))
    op.execute(pg_insert(Demand.__table__).from_select(
        ["shop_id", "product_id", "factor", "velocity", "frequency", "samples"], opening_demand,
        include_defaults=False,
    ).on_conflict_do_nothing())
    op.execute("""
        CREATE FUNCTION protect_financial_history() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'financial history is append-only';
        END;
        $$
    """)
    for table in ("operations", "operation_lines"):
        op.execute(f"""
            CREATE TRIGGER protect_{table}
            BEFORE UPDATE OR DELETE OR TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION protect_financial_history()
        """)


def downgrade():
    Base.metadata.drop_all(op.get_bind(), checkfirst=False)
    op.execute("DROP FUNCTION protect_financial_history()")
