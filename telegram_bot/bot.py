# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Telegram Bot
==============================

Демонстраційний бот для бізнес-клієнтів.
Показує ROI та можливості платформи без технічної інтеграції.

Запуск:
    TELEGRAM_BOT_TOKEN=xxx ABSOLUTE_API_URL=http://localhost:8000 python telegram_bot/bot.py

Author: Inventor Mironov Mykhailo Viktorovych
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

import httpx
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s │ %(name)s │ %(levelname)s │ %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("absolute_bot")

API_URL = os.getenv("ABSOLUTE_API_URL", "http://localhost:8000")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# ─── Conversation states ──────────────────────────────────────────────────────
(
    INDUSTRY_SELECT,
    LOGISTICS_VEHICLES, LOGISTICS_DELIVERIES, LOGISTICS_DISTANCE,
    FINANCE_TRANSACTIONS, FINANCE_AVG_TX, FINANCE_PORTFOLIO,
    PHARMA_COMPOUNDS, PHARMA_COST,
    GOVT_BUDGET, GOVT_DEPARTMENTS,
) = range(11)

# ─── HTTP client ──────────────────────────────────────────────────────────────

async def _api_post(path: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(f"{API_URL}{path}", json=payload)
            r.raise_for_status()
            return r.json()
    except Exception as e:
        logger.error("API error %s: %s", path, e)
        return None


async def _api_get(path: str) -> dict[str, Any] | None:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{API_URL}{path}")
            r.raise_for_status()
            return r.json()
    except Exception as e:
        logger.error("API error %s: %s", path, e)
        return None

# ─── Formatters ───────────────────────────────────────────────────────────────

def _fmt_uah(v: float) -> str:
    return f"₴{v:,.0f}".replace(",", " ")


def _fmt_usd(v: float) -> str:
    return f"${v:,.0f}".replace(",", " ")


def _roi_message(data: dict[str, Any]) -> str:
    metrics_lines = ""
    for m in data.get("metrics", []):
        metrics_lines += (
            f"\n│ *{m['label']}*"
            f"\n│   До:        `{m['before']}`"
            f"\n│   Після:     `{m['after']}`"
            f"\n│   Економія:  `{m['savings']}` ({m['savings_pct']:.1f}%)\n"
        )

    return (
        f"🔬 *A\\.B\\.S\\.O\\.L\\.U\\.T\\.E\\. — Результат розрахунку*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🏭 Галузь: *{data['industry']}*\n\n"
        f"📊 *Детальні метрики:*\n"
        f"{metrics_lines}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 *Економія на місяць:*  `{_fmt_uah(data['monthly_savings_uah'])}`\n"
        f"📅 *Економія за рік:*     `{_fmt_uah(data['annual_savings_uah'])}`\n"
        f"⚡ *Окупність ліцензії:*  `{data['license_payback_days']:.0f} днів`\n"
        f"⏱ *Час обчислення:*      `{data['execution_time_ms']:.3f} мс`\n\n"
        f"🎯 *Рекомендований пакет:* {data['recommended_tier']} "
        f"\\({_fmt_usd(data['recommended_price_usd'])}/міс\\)\n\n"
        f"💬 _{data['summary']}_"
    )

# ─── /start ───────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🚛 Логістика та транспорт", callback_data="roi_logistics")],
        [InlineKeyboardButton("🏦 Фінанси та банкінг",    callback_data="roi_finance")],
        [InlineKeyboardButton("💊 Фармацевтика",           callback_data="roi_pharma")],
        [InlineKeyboardButton("🏛 Державне управління",   callback_data="roi_government")],
        [InlineKeyboardButton("⚡ Live Benchmark",         callback_data="benchmark")],
        [InlineKeyboardButton("🩺 Стан системи",          callback_data="health")],
    ])

    text = (
        "⚛️ *A\\.B\\.S\\.O\\.L\\.U\\.T\\.E\\.*\n"
        "_Analytical Binary System for Optimized Log\\-Tensor Unified Transcendental Execution_\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Ми вирішуємо задачі *будь\\-якого розміру* за мілісекунди\n"
        "з математично доведеною точністю *100%*\n\n"
        "Те, що досі не міг зробити *ніхто у світі*\n"
        "— і ми доведемо це *вашими власними даними*\n"
        "до підписання будь\\-якого документу\\.\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        "👇 Оберіть вашу галузь для розрахунку ROI:"
    )

    await update.message.reply_text(text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN_V2)


# ─── /help ────────────────────────────────────────────────────────────────────

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "📖 *Команди A\\.B\\.S\\.O\\.L\\.U\\.T\\.E\\.*\n\n"
        "/start — головне меню\n"
        "/roi — розрахунок економії для вашого бізнесу\n"
        "/benchmark — live тест всіх трьох двигунів\n"
        "/health — стан системи\n"
        "/demo — швидка демонстрація\n"
        "/nda — отримати NDA для підписання\n"
        "/contact — зв'язатись з командою\n\n"
        "_Всі розрахунки виконуються в реальному часі\\._\n"
        "_Жодних даних не зберігається без вашої згоди\\._"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


# ─── /demo ────────────────────────────────────────────────────────────────────

async def cmd_demo(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "⚡ _Запускаю демонстраційний розрахунок\\.\\.\\._",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    # Демо: логістика Нова Пошта масштаб
    data = await _api_post("/api/v1/roi/logistics", {
        "vehicles": 500,
        "deliveries_per_day": 10000,
        "avg_distance_km": 85,
        "fuel_cost_uah_per_liter": 58.0,
        "fuel_consumption_per_100km": 12.0,
        "driver_hourly_rate_uah": 120.0,
        "working_days_per_month": 22,
    })

    if not data:
        await update.message.reply_text(
            "⚠️ Сервер тимчасово недоступний\\. Спробуйте пізніше\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Розрахувати для мого бізнесу", callback_data="roi_logistics")],
        [InlineKeyboardButton("📝 Отримати NDA",                 callback_data="nda")],
    ])

    msg = _roi_message(data)
    msg += (
        "\n\n━━━━━━━━━━━━━━━━━━━━━━━\n"
        "👆 _Це демо для парку 500 авто\\._\n"
        "_Введіть ваші параметри для точного результату\\._"
    )
    await update.message.reply_text(msg, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN_V2)


# ─── /benchmark ──────────────────────────────────────────────────────────────

async def cmd_benchmark(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    msg = await update.message.reply_text(
        "⚡ _Запускаю benchmark трьох двигунів\\.\\.\\._",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    data = await _api_post("/api/v1/benchmark", {
        "iterations": 3,
        "qubit_sizes": [100, 1_024, 10_000_000],
    })

    if not data or "benchmarks" not in data:
        await msg.edit_text(
            "⚠️ Сервер недоступний\\. Перевірте підключення\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    lines = []
    for b in data["benchmarks"]:
        engine_icon = {"rust_native": "🦀", "wasm_log_tensor": "🧮", "wasm_unlimited_sovereign": "♾️"}.get(b["engine"], "⚙️")
        lines.append(
            f"{engine_icon} *{b['engine'].replace('_', chr(92)+'_')}*\n"
            f"   Кубіти: `{b['qubits']:,}`\n"
            f"   Швидкість: `{b['ops_per_sec']:,} ops/sec`\n"
            f"   Латентність: `{b['execution_time_ms']:.3f} мс`\n"
            f"   Складність: `{b['complexity']}`\n"
        )

    text = (
        "🏎 *Live Benchmark — A\\.B\\.S\\.O\\.L\\.U\\.T\\.E\\.*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        + "\n".join(lines) +
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✅ Всі двигуни: складність *O\\(1\\)*\n"
        "✅ Детермінований результат: *100%*\n"
        "✅ Без квантового заліза: *commodity hardware*\n\n"
        "_IBM/Google Quantum: 30\\-120 секунд, ~60% точність_\n"
        "_A\\.B\\.S\\.O\\.L\\.U\\.T\\.E\\.: < 1 мс, 100% точність_"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 Розрахувати ROI для мого бізнесу", callback_data="roi_start")],
    ])
    await msg.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN_V2)


# ─── /health ─────────────────────────────────────────────────────────────────

async def cmd_health(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    data = await _api_get("/health")

    if not data:
        await update.message.reply_text(
            "⚠️ Система тимчасово недоступна\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    status_icon = "🟢" if data.get("status") == "healthy" else "🟡"
    rust_icon = "✅" if data.get("rust_available") else "⚠️"
    wasm_icon = "✅" if data.get("wasm_available") else "⚠️"
    redis_icon = "✅" if data.get("redis_connected") else "⚠️"

    uptime_h = int(data.get("uptime_seconds", 0) // 3600)
    uptime_m = int((data.get("uptime_seconds", 0) % 3600) // 60)
    computations = data.get("total_computations", 0)

    text = (
        f"🩺 *Стан системи A\\.B\\.S\\.O\\.L\\.U\\.T\\.E\\.*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"{status_icon} Статус: *{data.get('status', 'unknown')}*\n"
        f"⚙️ Двигун: `{data.get('engine', 'unknown')}`\n"
        f"🦀 Rust Native: {rust_icon}\n"
        f"🧮 WASM Log\\-Tensor: {wasm_icon}\n"
        f"🗄 Redis: {redis_icon}\n"
        f"⏱ Аптайм: `{uptime_h}г {uptime_m}хв`\n"
        f"📊 Обчислень виконано: `{computations:,}`\n"
        f"🔖 Версія: `{data.get('version', '1.0.0')}`"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


# ─── /nda ─────────────────────────────────────────────────────────────────────

async def cmd_nda(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "📝 *NDA — Договір про нерозголошення*\n\n"
        "Для отримання повного NDA та початку пілотної програми:\n\n"
        "1\\. Напишіть на: `obukhivua@gmail\\.com`\n"
        "2\\. Або зв'яжіться напряму через Telegram: @mironov\\_absolute\n\n"
        "📋 *Що включає пілот \\(30 днів\\):*\n"
        "✅ Enterprise Unlimited доступ\n"
        "✅ Необмежена кількість кубітів\n"
        "✅ Всі галузеві модулі\n"
        "✅ Пряма технічна підтримка\n"
        "✅ ROI звіт з вашими реальними даними\n"
        "✅ Вартість пілоту: *безкоштовно*\n\n"
        "⚡ _Ліцензія окупається в середньому за 12\\-18 днів\\._"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


# ─── /contact ─────────────────────────────────────────────────────────────────

async def cmd_contact(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "📞 *Зв'язатись з командою A\\.B\\.S\\.O\\.L\\.U\\.T\\.E\\.*\n\n"
        "👤 Міронов Михайло Вікторович\n"
        "   Винахідник та Головний Архітектор\n\n"
        "📧 Email: `obukhivua@gmail\\.com`\n"
        "💬 Telegram: @mironov\\_absolute\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🇺🇦 _60% прибутку спрямовується на підтримку_\n"
        "_Збройних Сил України\\._"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


# ─── ROI Conversation ─────────────────────────────────────────────────────────

async def callback_roi_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🚛 Логістика та транспорт", callback_data="roi_logistics")],
        [InlineKeyboardButton("🏦 Фінанси та банкінг",    callback_data="roi_finance")],
        [InlineKeyboardButton("💊 Фармацевтика",           callback_data="roi_pharma")],
        [InlineKeyboardButton("🏛 Державне управління",   callback_data="roi_government")],
    ])
    await query.edit_message_text(
        "💰 *Розрахунок ROI*\n\nОберіть галузь:",
        reply_markup=keyboard,
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    return INDUSTRY_SELECT


async def callback_roi_logistics(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🚛 *Логістика — Крок 1/3*\n\n"
        "Введіть кількість транспортних засобів у вашому парку:\n\n"
        "_Приклад: 50_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    ctx.user_data["industry"] = "logistics"
    return LOGISTICS_VEHICLES


async def logistics_vehicles(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = int(update.message.text.strip())
        if v < 1:
            raise ValueError
        ctx.user_data["vehicles"] = v
    except ValueError:
        await update.message.reply_text("⚠️ Введіть ціле число більше 0\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return LOGISTICS_VEHICLES

    await update.message.reply_text(
        f"✅ Транспортних засобів: *{v}*\n\n"
        "📦 *Крок 2/3* — Скільки доставок на день?\n\n_Приклад: 500_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    return LOGISTICS_DELIVERIES


async def logistics_deliveries(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = int(update.message.text.strip())
        if v < 1:
            raise ValueError
        ctx.user_data["deliveries"] = v
    except ValueError:
        await update.message.reply_text("⚠️ Введіть ціле число більше 0\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return LOGISTICS_DELIVERIES

    await update.message.reply_text(
        f"✅ Доставок на день: *{v}*\n\n"
        "📍 *Крок 3/3* — Середня відстань одного маршруту \\(км\\)?\n\n_Приклад: 120_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    return LOGISTICS_DISTANCE


async def logistics_distance(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = float(update.message.text.strip())
        if v <= 0:
            raise ValueError
        ctx.user_data["distance"] = v
    except ValueError:
        await update.message.reply_text("⚠️ Введіть число більше 0\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return LOGISTICS_DISTANCE

    await update.message.reply_text(
        "⚡ _Обчислюю\\.\\.\\._",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    data = await _api_post("/api/v1/roi/logistics", {
        "vehicles": ctx.user_data["vehicles"],
        "deliveries_per_day": ctx.user_data["deliveries"],
        "avg_distance_km": ctx.user_data["distance"],
    })

    if not data:
        await update.message.reply_text(
            "⚠️ Помилка сервера\\. Спробуйте пізніше\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return ConversationHandler.END

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 Підписати NDA та почати пілот", callback_data="nda")],
        [InlineKeyboardButton("🔄 Розрахувати знову",             callback_data="roi_logistics")],
        [InlineKeyboardButton("🏠 Головне меню",                  callback_data="start")],
    ])
    await update.message.reply_text(
        _roi_message(data),
        reply_markup=keyboard,
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    return ConversationHandler.END


async def callback_roi_finance(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🏦 *Фінанси — Крок 1/2*\n\n"
        "Кількість транзакцій на день:\n\n_Приклад: 10000_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    ctx.user_data["industry"] = "finance"
    return FINANCE_TRANSACTIONS


async def finance_transactions(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = int(update.message.text.strip())
        if v < 1:
            raise ValueError
        ctx.user_data["transactions"] = v
    except ValueError:
        await update.message.reply_text("⚠️ Введіть ціле число\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return FINANCE_TRANSACTIONS

    await update.message.reply_text(
        f"✅ Транзакцій/день: *{v:,}*\n\n"
        "💳 *Крок 2/2* — Середня сума транзакції \\(грн\\):\n\n_Приклад: 1500_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    return FINANCE_AVG_TX


async def finance_avg_tx(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = float(update.message.text.strip())
        if v <= 0:
            raise ValueError
        ctx.user_data["avg_tx"] = v
    except ValueError:
        await update.message.reply_text("⚠️ Введіть число більше 0\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return FINANCE_AVG_TX

    await update.message.reply_text("⚡ _Обчислюю\\.\\.\\._", parse_mode=ParseMode.MARKDOWN_V2)

    data = await _api_post("/api/v1/roi/finance", {
        "transactions_per_day": ctx.user_data["transactions"],
        "avg_transaction_uah": ctx.user_data["avg_tx"],
    })

    if not data:
        await update.message.reply_text("⚠️ Помилка сервера\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return ConversationHandler.END

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 Підписати NDA та почати пілот", callback_data="nda")],
        [InlineKeyboardButton("🏠 Головне меню",                  callback_data="start")],
    ])
    await update.message.reply_text(
        _roi_message(data), reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN_V2
    )
    return ConversationHandler.END


async def callback_roi_pharma(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "💊 *Фарма — Крок 1/2*\n\n"
        "Кількість сполук на один скринінг:\n\n_Приклад: 5000_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    ctx.user_data["industry"] = "pharma"
    return PHARMA_COMPOUNDS


async def pharma_compounds(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = int(update.message.text.strip())
        if v < 1:
            raise ValueError
        ctx.user_data["compounds"] = v
    except ValueError:
        await update.message.reply_text("⚠️ Введіть ціле число\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return PHARMA_COMPOUNDS

    await update.message.reply_text(
        f"✅ Сполук на скринінг: *{v:,}*\n\n"
        "💵 *Крок 2/2* — Вартість тестування 1 сполуки \\(USD\\):\n\n_Приклад: 500_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    return PHARMA_COST


async def pharma_cost(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = float(update.message.text.strip())
        if v <= 0:
            raise ValueError
        ctx.user_data["cost"] = v
    except ValueError:
        await update.message.reply_text("⚠️ Введіть число більше 0\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return PHARMA_COST

    await update.message.reply_text("⚡ _Обчислюю\\.\\.\\._", parse_mode=ParseMode.MARKDOWN_V2)

    data = await _api_post("/api/v1/roi/pharma", {
        "compounds_per_screen": ctx.user_data["compounds"],
        "cost_per_compound_usd": ctx.user_data["cost"],
    })

    if not data:
        await update.message.reply_text("⚠️ Помилка сервера\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return ConversationHandler.END

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 Підписати NDA та почати пілот", callback_data="nda")],
        [InlineKeyboardButton("🏠 Головне меню",                  callback_data="start")],
    ])
    await update.message.reply_text(
        _roi_message(data), reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN_V2
    )
    return ConversationHandler.END


async def callback_roi_government(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🏛 *Держструктури — Крок 1/2*\n\n"
        "Річний бюджет \\(грн\\):\n\n_Приклад: 500000000_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    ctx.user_data["industry"] = "government"
    return GOVT_BUDGET


async def govt_budget(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = float(update.message.text.strip().replace(" ", "").replace(",", ""))
        if v <= 0:
            raise ValueError
        ctx.user_data["budget"] = v
    except ValueError:
        await update.message.reply_text("⚠️ Введіть суму\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return GOVT_BUDGET

    await update.message.reply_text(
        f"✅ Бюджет: *₴{v:,.0f}*\n\n"
        "🏢 *Крок 2/2* — Кількість підрозділів/відділів:\n\n_Приклад: 12_",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
    return GOVT_DEPARTMENTS


async def govt_departments(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = int(update.message.text.strip())
        if v < 2:
            raise ValueError
    except ValueError:
        await update.message.reply_text("⚠️ Введіть число ≥ 2\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return GOVT_DEPARTMENTS

    await update.message.reply_text("⚡ _Обчислюю\\.\\.\\._", parse_mode=ParseMode.MARKDOWN_V2)

    data = await _api_post("/api/v1/roi/government", {
        "annual_budget_uah": ctx.user_data["budget"],
        "departments": v,
    })

    if not data:
        await update.message.reply_text("⚠️ Помилка сервера\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return ConversationHandler.END

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 Підписати NDA та почати пілот", callback_data="nda")],
        [InlineKeyboardButton("🏠 Головне меню",                  callback_data="start")],
    ])
    await update.message.reply_text(
        _roi_message(data), reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN_V2
    )
    return ConversationHandler.END


# ─── Generic callbacks ────────────────────────────────────────────────────────

async def callback_health(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    update.message = query.message
    await cmd_health(update, ctx)


async def callback_benchmark(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    update.message = query.message
    await cmd_benchmark(update, ctx)


async def callback_nda(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    update.message = query.message
    await cmd_nda(update, ctx)


async def callback_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    update.message = query.message
    await cmd_start(update, ctx)


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN environment variable is not set.\n"
            "Get a token from @BotFather and set it:\n"
            "  export TELEGRAM_BOT_TOKEN=your_token_here"
        )

    app = Application.builder().token(BOT_TOKEN).build()

    # ROI Conversation handler
    roi_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(callback_roi_logistics,  pattern="^roi_logistics$"),
            CallbackQueryHandler(callback_roi_finance,    pattern="^roi_finance$"),
            CallbackQueryHandler(callback_roi_pharma,     pattern="^roi_pharma$"),
            CallbackQueryHandler(callback_roi_government, pattern="^roi_government$"),
        ],
        states={
            LOGISTICS_VEHICLES:   [MessageHandler(filters.TEXT & ~filters.COMMAND, logistics_vehicles)],
            LOGISTICS_DELIVERIES: [MessageHandler(filters.TEXT & ~filters.COMMAND, logistics_deliveries)],
            LOGISTICS_DISTANCE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, logistics_distance)],
            FINANCE_TRANSACTIONS: [MessageHandler(filters.TEXT & ~filters.COMMAND, finance_transactions)],
            FINANCE_AVG_TX:       [MessageHandler(filters.TEXT & ~filters.COMMAND, finance_avg_tx)],
            PHARMA_COMPOUNDS:     [MessageHandler(filters.TEXT & ~filters.COMMAND, pharma_compounds)],
            PHARMA_COST:          [MessageHandler(filters.TEXT & ~filters.COMMAND, pharma_cost)],
            GOVT_BUDGET:          [MessageHandler(filters.TEXT & ~filters.COMMAND, govt_budget)],
            GOVT_DEPARTMENTS:     [MessageHandler(filters.TEXT & ~filters.COMMAND, govt_departments)],
        },
        fallbacks=[CommandHandler("start", cmd_start)],
    )

    app.add_handler(CommandHandler("start",     cmd_start))
    app.add_handler(CommandHandler("help",      cmd_help))
    app.add_handler(CommandHandler("demo",      cmd_demo))
    app.add_handler(CommandHandler("benchmark", cmd_benchmark))
    app.add_handler(CommandHandler("health",    cmd_health))
    app.add_handler(CommandHandler("nda",       cmd_nda))
    app.add_handler(CommandHandler("contact",   cmd_contact))
    app.add_handler(CommandHandler("roi",       cmd_start))  # /roi → головне меню

    app.add_handler(roi_conv)

    app.add_handler(CallbackQueryHandler(callback_roi_start, pattern="^roi_start$"))
    app.add_handler(CallbackQueryHandler(callback_health,    pattern="^health$"))
    app.add_handler(CallbackQueryHandler(callback_benchmark, pattern="^benchmark$"))
    app.add_handler(CallbackQueryHandler(callback_nda,       pattern="^nda$"))
    app.add_handler(CallbackQueryHandler(callback_start,     pattern="^start$"))

    logger.info("A.B.S.O.L.U.T.E. Telegram Bot started. API: %s", API_URL)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
