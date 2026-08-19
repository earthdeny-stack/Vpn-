from datetime import UTC, datetime, timedelta
from io import BytesIO

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def metrics_chart(rows: list[dict], days: int = 14) -> bytes:
    by_day = {row["day"]: row for row in rows}
    dates = [(datetime.now(UTC) - timedelta(days=i)).date() for i in reversed(range(days))]
    labels = [day.strftime("%d.%m") for day in dates]
    joins = [by_day.get(day.isoformat(), {}).get("joins", 0) or 0 for day in dates]
    successes = [by_day.get(day.isoformat(), {}).get("successes", 0) or 0 for day in dates]
    errors = [by_day.get(day.isoformat(), {}).get("errors", 0) or 0 for day in dates]

    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(10, 5))
    fig.patch.set_facecolor("#111827")
    ax.set_facecolor("#111827")
    ax.plot(labels, joins, marker="o", linewidth=2, label="Новые пользователи", color="#60a5fa")
    ax.plot(labels, successes, marker="o", linewidth=2, label="Успех", color="#34d399")
    ax.plot(labels, errors, marker="o", linewidth=2, label="Ошибки", color="#f87171")
    ax.set_title("Метрики за 14 дней", fontsize=16, pad=15)
    ax.grid(alpha=0.15)
    ax.legend()
    ax.tick_params(axis="x", rotation=35)
    fig.tight_layout()
    output = BytesIO()
    fig.savefig(output, format="png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    return output.getvalue()
