"""Тавани за разход на AI, следени в PostgreSQL (ai_usage_logs).

Мястото се РЕЗЕРВИРА преди извикването под транзакционна advisory ключалка, така че паралелни заявки
не могат да прескочат тавана. Неуспешните извиквания също се броят (доставчикът може да ги таксува).
Разходът е оценка: брой извиквания × AI_COST_PER_CALL_EUR. Дните и месеците са по UTC.
"""
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from .config import get_settings
from .models import AiUsageLog

_LOCK_KEY = 0x52455553  # "REUS"


class QuotaExceeded(Exception):
    def __init__(self, scope: str, message: str, retry_after: int):
        super().__init__(message)
        self.scope, self.message, self.retry_after = scope, message, retry_after


def _periods(now: datetime) -> tuple[datetime, datetime, datetime, datetime]:
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month = day.replace(day=1)
    return day, month, day + timedelta(days=1), (month + timedelta(days=32)).replace(day=1)


def _totals(db: Session, user_id: uuid.UUID | None, day: datetime, month: datetime):
    return db.execute(
        select(
            func.count().filter(AiUsageLog.user_id == user_id, AiUsageLog.created_at >= day),
            func.count().filter(AiUsageLog.created_at >= day),
            func.count(),
            func.coalesce(func.sum(AiUsageLog.est_cost_eur), 0),
        ).where(AiUsageLog.created_at >= month)
    ).one()


def reserve(db: Session, user_id: uuid.UUID) -> int:
    """Проверява таваните и записва резервация (commit-ва). Вдига QuotaExceeded."""
    s = get_settings()
    now = datetime.now(timezone.utc)
    day, month, next_day, next_month = _periods(now)
    cost = Decimal(str(s.ai_cost_per_call_eur))
    db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})
    user_today, all_today, _, month_cost = _totals(db, user_id, day, month)

    exceeded = None
    if month_cost + cost > Decimal(str(s.max_monthly_ai_spend_eur)):
        exceeded = ("monthly_spend", "Месечният бюджет за AI анализи е изчерпан. Опитай следващия месец.", next_month)
    elif all_today >= s.max_global_ai_calls_per_day:
        exceeded = ("global_daily", "Общият дневен лимит за AI анализи е достигнат. Опитай утре.", next_day)
    elif user_today >= s.max_user_scans_per_day:
        exceeded = ("user_daily", f"Достигна дневния си лимит от {s.max_user_scans_per_day} AI анализа. Опитай утре.", next_day)
    if exceeded:
        db.rollback()  # освобождава ключалката
        scope, message, reset = exceeded
        raise QuotaExceeded(scope, message, max(1, int((reset - now).total_seconds())))

    row = AiUsageLog(user_id=user_id, provider=s.ai_provider.lower()[:20], model=s.ai_model[:80], status="reserved", est_cost_eur=cost)
    db.add(row)
    db.commit()
    return row.id


def finish(db: Session, usage_id: int, success: bool) -> None:
    db.execute(update(AiUsageLog).where(AiUsageLog.id == usage_id).values(status="success" if success else "failed"))
    db.commit()


def usage_summary(db: Session) -> dict:
    s = get_settings()
    day, month, _, _ = _periods(datetime.now(timezone.utc))
    _, all_today, calls_month, month_cost = _totals(db, None, day, month)
    return {
        "calls_today": all_today,
        "max_calls_per_day": s.max_global_ai_calls_per_day,
        "calls_this_month": calls_month,
        "est_spend_month_eur": round(float(month_cost), 4),
        "max_monthly_spend_eur": s.max_monthly_ai_spend_eur,
        "max_user_scans_per_day": s.max_user_scans_per_day,
        "cost_per_call_eur": s.ai_cost_per_call_eur,
    }
