import calendar
from datetime import date, datetime

CATEGORY_COLORS = {
    "food": {"color": "#f97316", "icon": "🍔"},
    "travel": {"color": "#3b82f6", "icon": "✈️"},
    "transport": {"color": "#0ea5e9", "icon": "🚗"},
    "shopping": {"color": "#ec4899", "icon": "🛍️"},
    "bills": {"color": "#eab308", "icon": "💡"},
    "utilities": {"color": "#f59e0b", "icon": "⚡"},
    "entertainment": {"color": "#8b5cf6", "icon": "🎬"},
    "health": {"color": "#10b981", "icon": "🏥"},
    "medical": {"color": "#059669", "icon": "💊"},
    "education": {"color": "#06b6d4", "icon": "🎓"},
    "groceries": {"color": "#84cc16", "icon": "🛒"},
    "salary": {"color": "#14b8a6", "icon": "💼"},
    "investment": {"color": "#6366f1", "icon": "📈"},
    "other": {"color": "#64748b", "icon": "📦"},
}

DEFAULT_PALETTE = [
    "#3b82f6", "#10b981", "#f97316", "#8b5cf6",
    "#ec4899", "#06b6d4", "#eab308", "#84cc16",
    "#14b8a6", "#f43f5e", "#6366f1", "#64748b"
]


def get_category_meta(category_name):
    """Return styling metadata (color and icon) for a category."""
    key = (category_name or "other").strip().lower()
    if key in CATEGORY_COLORS:
        return CATEGORY_COLORS[key]
    
    # Consistent fallback color from palette based on string hash
    idx = abs(hash(key)) % len(DEFAULT_PALETTE)
    return {"color": DEFAULT_PALETTE[idx], "icon": "🏷️"}


def calculate_budget_status(budget_amount, spent):
    """
    Calculate remaining amount, percentage used, and alert status for a budget.
    """
    budget_val = float(budget_amount or 0)
    spent_val = float(spent or 0)
    remaining = budget_val - spent_val

    if budget_val <= 0:
        percent = 100.0 if spent_val > 0 else 0.0
    else:
        percent = round((spent_val / budget_val) * 100, 1)

    if percent >= 100:
        status = "Exceeded"
        level = "danger"
        badge = "🔴 Exceeded"
    elif percent >= 85:
        status = "Critical"
        level = "warning"
        badge = "🟠 Critical"
    elif percent >= 60:
        status = "Moderate"
        level = "caution"
        badge = "🟡 Moderate"
    else:
        status = "Safe"
        level = "success"
        badge = "🟢 Safe"

    return {
        "budget": budget_val,
        "spent": spent_val,
        "remaining": remaining,
        "percent": min(percent, 100.0),
        "raw_percent": percent,
        "status": status,
        "level": level,
        "badge": badge
    }


def calculate_monthly_forecast(current_month_spent, target_date=None):
    """
    Calculate run-rate and projected end-of-month spend based on days elapsed.
    """
    today = target_date or date.today()
    spent = float(current_month_spent or 0)

    _, total_days = calendar.monthrange(today.year, today.month)
    days_elapsed = max(today.day, 1)
    days_remaining = max(total_days - days_elapsed, 0)

    daily_burn_rate = spent / days_elapsed
    projected_total = round(daily_burn_rate * total_days, 2)

    return {
        "daily_burn_rate": round(daily_burn_rate, 2),
        "projected_total": projected_total,
        "days_elapsed": days_elapsed,
        "days_remaining": days_remaining,
        "total_days": total_days
    }


def generate_smart_insights(total_income, total_spent, total_budget, budget_analysis, top_category, forecast, currency="₹"):
    """
    Generate proactive, human-friendly financial insights and recommendations.
    """
    insights = []
    
    # 1. Savings Rate / Cash Flow Insight
    if total_income > 0:
        savings = total_income - total_spent
        savings_rate = round((savings / total_income) * 100, 1)
        if savings_rate >= 20:
            insights.append({
                "type": "success",
                "icon": "🎉",
                "title": "Healthy Savings Rate",
                "message": f"You're saving {savings_rate}% of your income this period ({currency}{savings:,.2f} retained). Keep up the great discipline!"
            })
        elif savings_rate > 0:
            insights.append({
                "type": "info",
                "icon": "💡",
                "title": "Positive Cash Flow",
                "message": f"Your current savings rate is {savings_rate}%. Aim for 20% to build a solid emergency buffer."
            })
        else:
            insights.append({
                "type": "danger",
                "icon": "⚠️",
                "title": "Negative Cash Flow",
                "message": f"You have spent {currency}{abs(savings):,.2f} more than your recorded income for this period."
            })
    elif total_spent > 0 and total_income == 0:
        insights.append({
            "type": "info",
            "icon": "💵",
            "title": "Track Your Income",
            "message": "Add your monthly income to unlock savings rate analysis and comprehensive cash flow tracking."
        })

    # 2. Budget Alert Insight
    exceeded = [b for b in budget_analysis if b.get("status") == "Exceeded"]
    critical = [b for b in budget_analysis if b.get("status") == "Critical"]

    if exceeded:
        cats = ", ".join([b["category"] for b in exceeded[:2]])
        insights.append({
            "type": "danger",
            "icon": "🚨",
            "title": "Budget Exceeded",
            "message": f"You have exceeded your allocated budget in: {cats}. Review these expenses to curb overspending."
        })
    elif critical:
        cats = ", ".join([b["category"] for b in critical[:2]])
        insights.append({
            "type": "warning",
            "icon": "⚡",
            "title": "Budget Alert",
            "message": f"Approaching limit (over 85% used) in: {cats}. Slow down discretionary spending in these areas."
        })
    elif total_budget > 0 and not exceeded and not critical:
        insights.append({
            "type": "success",
            "icon": "🎯",
            "title": "On Track with Budgets",
            "message": "All your active category budgets are within safe thresholds for this period."
        })

    # 3. Forecast / Pace Insight
    if forecast and forecast.get("daily_burn_rate", 0) > 0:
        burn = forecast["daily_burn_rate"]
        projected = forecast["projected_total"]
        days_left = forecast["days_remaining"]
        insights.append({
            "type": "info",
            "icon": "📊",
            "title": "Monthly Spending Pace",
            "message": f"You are averaging {currency}{burn:,.2f}/day. At this pace, your projected monthly total will reach {currency}{projected:,.2f} ({days_left} days left)."
        })

    # 4. Top Category Dominance
    if top_category and total_spent > 0:
        cat_name = top_category.get("category", "")
        cat_total = float(top_category.get("total", 0))
        pct = round((cat_total / total_spent) * 100, 1)
        if pct >= 35:
            insights.append({
                "type": "caution",
                "icon": "🏷️",
                "title": f"High Concentration in {cat_name}",
                "message": f"{cat_name} makes up {pct}% of your total spending ({currency}{cat_total:,.2f})."
            })

    return insights
