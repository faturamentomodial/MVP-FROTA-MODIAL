from decimal import Decimal
from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, JSON, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base
from app.models.entities import TimestampMixin


class CostBudget(TimestampMixin, Base):
    __tablename__ = 'cost_budgets'
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey('route_plans.id'), unique=True, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    original: Mapped[dict] = mapped_column(JSON, nullable=False)
    current: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)


class TripExpense(TimestampMixin, Base):
    __tablename__ = 'trip_expenses'
    __table_args__ = (UniqueConstraint('trip_id', 'request_key', name='uq_expense_request'),
                      CheckConstraint('amount >= 0', name='ck_expense_amount'))
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey('trips.id'), index=True, nullable=False)
    request_key: Mapped[str] = mapped_column(String(80), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    receipt: Mapped[str | None] = mapped_column(String(1000))
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
