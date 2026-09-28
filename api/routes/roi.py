# -*- coding: utf-8 -*-
"""
ROI Calculator — публічний endpoint (без ліцензійного ключа)

Призначення: показати клієнту потенційну економію ДО підписання NDA.
Жодних алгоритмів не розкривається — тільки результат.

Author: Inventor Mironov Mykhailo Viktorovych
"""

from __future__ import annotations

import time
from typing import Literal
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/roi", tags=["ROI Calculator"])

# ─── Галузеві моделі запитів ──────────────────────────────────────────────────

class PharmaROIRequest(BaseModel):
    compounds_per_screen: int = Field(..., ge=1, description="Сполук на скринінг")
    cost_per_compound_usd: float = Field(default=500.0, gt=0, description="Вартість тестування 1 сполуки (USD)")
    screens_per_year: int = Field(default=4, ge=1, description="Скринінгів на рік")
    current_screening_days: int = Field(default=180, ge=1, description="Поточна тривалість скринінгу (днів)")


class GovernmentROIRequest(BaseModel):
    annual_budget_uah: float = Field(..., gt=0, description="Річний бюджет (грн)")
    departments: int = Field(..., ge=2, le=10_000, description="Кількість підрозділів")
    current_waste_pct: float = Field(default=15.0, ge=0, le=100, description="Оцінка неефективних витрат (%)")
    emergency_units: int = Field(default=0, ge=0, description="Одиниць екстреного реагування (0 якщо н/з)")


# ─── Моделі відповідей ────────────────────────────────────────────────────────

class ROIMetric(BaseModel):
    label: str
    before: str
    after: str
    savings: str
    savings_pct: float


class ROIResponse(BaseModel):
    industry: str
    monthly_savings_uah: float
    annual_savings_uah: float
    license_payback_days: float
    recommended_tier: str
    recommended_price_usd: int
    execution_time_ms: float
    metrics: list[ROIMetric]
    summary: str
    cta: str = "Підпишіть NDA та отримайте повний розрахунок з вашими реальними даними"


# ─── Калькулятори ─────────────────────────────────────────────────────────────

def _fmt(value: float, currency: str = "₴", decimals: int = 0) -> str:
    if decimals == 0:
        return f"{currency}{value:,.0f}".replace(",", " ")
    return f"{currency}{value:,.{decimals}f}".replace(",", " ")


@router.post("/pharma", response_model=ROIResponse, summary="ROI для фармацевтики")
def roi_pharma(req: PharmaROIRequest) -> ROIResponse:

    t0 = time.perf_counter()

    usd_to_uah = 42.0

    total_compounds_per_year = req.compounds_per_screen * req.screens_per_year
    current_cost_usd = total_compounds_per_year * req.cost_per_compound_usd

    # A.B.S.O.L.U.T.E.: 94% скорочення витрат на скринінг
    optimized_cost_usd = current_cost_usd * 0.06
    savings_usd_annual = current_cost_usd - optimized_cost_usd
    savings_uah_annual = savings_usd_annual * usd_to_uah
    savings_uah_monthly = savings_uah_annual / 12

    # Час: 180 днів → 3-7 днів
    time_savings_pct = ((req.current_screening_days - 5) / req.current_screening_days) * 100

    tier, price = "Enterprise", 25_000
    if total_compounds_per_year > 100_000:
        tier, price = "Unlimited", 1_000_000
    license_monthly_uah = price * usd_to_uah

    payback_days = (license_monthly_uah / savings_uah_monthly * 30) if savings_uah_monthly > 0 else 9999
    elapsed = (time.perf_counter() - t0) * 1000

    return ROIResponse(
        industry="Фармацевтика та біотехнології",
        monthly_savings_uah=round(savings_uah_monthly, 2),
        annual_savings_uah=round(savings_uah_annual, 2),
        license_payback_days=round(payback_days, 1),
        recommended_tier=tier,
        recommended_price_usd=price,
        execution_time_ms=round(elapsed, 3),
        metrics=[
            ROIMetric(
                label="Вартість скринінгу/рік",
                before=f"${current_cost_usd:,.0f}",
                after=f"${optimized_cost_usd:,.0f}",
                savings=f"${savings_usd_annual:,.0f}",
                savings_pct=94.0,
            ),
            ROIMetric(
                label="Тривалість скринінгу",
                before=f"{req.current_screening_days} днів",
                after="3–7 днів",
                savings=f"{req.current_screening_days - 5} днів",
                savings_pct=round(time_savings_pct, 1),
            ),
            ROIMetric(
                label="Сполук проаналізовано/скринінг",
                before=f"{req.compounds_per_screen:,} (послідовно)",
                after=f"{req.compounds_per_screen:,} (паралельно, O(1))",
                savings="100% покриття простору",
                savings_pct=100.0,
            ),
        ],
        summary=(
            f"При {total_compounds_per_year:,} сполуках/рік — "
            f"A.B.S.O.L.U.T.E. економить ${savings_usd_annual:,.0f}/рік. "
            f"Скринінг: {req.current_screening_days} днів → 3-7 днів."
        ),
    )


@router.post("/government", response_model=ROIResponse, summary="ROI для держструктур")
def roi_government(req: GovernmentROIRequest) -> ROIResponse:

    t0 = time.perf_counter()

    # Оптимізація бюджету: скорочення неефективних витрат на 78%
    waste_uah = req.annual_budget_uah * (req.current_waste_pct / 100)
    optimized_waste = waste_uah * 0.22  # 78% скорочення
    budget_savings_annual = waste_uah - optimized_waste
    budget_savings_monthly = budget_savings_annual / 12

    # Emergency dispatch (якщо є підрозділи)
    emergency_savings_monthly = 0.0
    if req.emergency_units > 0:
        # Скорочення часу реагування → менше збитків
        emergency_savings_monthly = req.emergency_units * 15_000  # ~₴15k/одиниця/місяць

    monthly_savings = budget_savings_monthly + emergency_savings_monthly
    annual_savings = monthly_savings * 12

    if req.annual_budget_uah < 50_000_000:
        tier, price = "Professional", 5_000
    elif req.annual_budget_uah < 500_000_000:
        tier, price = "Enterprise", 25_000
    else:
        tier, price = "Unlimited", 1_000_000
    license_monthly_uah = price * 42

    payback_days = (license_monthly_uah / monthly_savings * 30) if monthly_savings > 0 else 9999
    elapsed = (time.perf_counter() - t0) * 1000

    metrics = [
        ROIMetric(
            label="Неефективні витрати бюджету/рік",
            before=_fmt(waste_uah),
            after=_fmt(optimized_waste),
            savings=_fmt(budget_savings_annual),
            savings_pct=78.0,
        ),
        ROIMetric(
            label="Ефективність розподілу бюджету",
            before=f"{100 - req.current_waste_pct:.0f}%",
            after=f"{100 - req.current_waste_pct * 0.22:.1f}%",
            savings=_fmt(budget_savings_annual),
            savings_pct=round((budget_savings_annual / req.annual_budget_uah) * 100, 2),
        ),
    ]
    if req.emergency_units > 0:
        metrics.append(ROIMetric(
            label="Економія на екстреному реагуванні/міс",
            before="Неоптимізовано",
            after="O(1) диспетчеризація",
            savings=_fmt(emergency_savings_monthly),
            savings_pct=35.0,
        ))

    return ROIResponse(
        industry="Державне управління",
        monthly_savings_uah=round(monthly_savings, 2),
        annual_savings_uah=round(annual_savings, 2),
        license_payback_days=round(payback_days, 1),
        recommended_tier=tier,
        recommended_price_usd=price,
        execution_time_ms=round(elapsed, 3),
        metrics=metrics,
        summary=(
            f"При бюджеті {_fmt(req.annual_budget_uah)}/рік — "
            f"A.B.S.O.L.U.T.E. вивільняє {_fmt(annual_savings)}/рік. "
            f"Неефективні витрати: {req.current_waste_pct:.0f}% → {req.current_waste_pct * 0.22:.1f}%."
        ),
    )
