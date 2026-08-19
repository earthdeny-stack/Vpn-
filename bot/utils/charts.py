import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from collections import defaultdict
import os
import io

async def generate_stats_chart(stats_data, filename="stats.png"):
    """
    stats_data: result of get_stats()
    events: list of rows type, d, cnt
    users: list of rows d, cnt
    """
    try:
        events = stats_data.get("events", [])
        users = stats_data.get("users", [])

        # Подготовка данных за 7 дней
        days = [(datetime.utcnow() - timedelta(days=i)).date().isoformat() for i in range(6, -1, -1)]
        
        success_by_day = defaultdict(int)
        error_by_day = defaultdict(int)
        users_by_day = defaultdict(int)

        for r in events:
            if r["type"] == "success":
                success_by_day[r["d"]] += r["cnt"]
            elif r["type"] == "error":
                error_by_day[r["d"]] += r["cnt"]
        
        for r in users:
            users_by_day[r["d"]] = r["cnt"]

        success_vals = [success_by_day.get(d, 0) for d in days]
        error_vals = [error_by_day.get(d, 0) for d in days]
        users_vals = [users_by_day.get(d, 0) for d in days]
        
        # Короткие лейблы
        day_labels = [d[5:] for d in days]  # MM-DD

        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(8, 8), facecolor='#1a1a2e')
        fig.suptitle('Ember VPN - Analytics (7 дней)', color='white', fontsize=14, fontweight='bold')

        # Успехи
        ax1.bar(day_labels, success_vals, color='#00ff9d', alpha=0.8, label='Success')
        ax1.set_title('✅ Успешные активации', color='white', fontsize=11)
        ax1.tick_params(colors='white')
        ax1.set_facecolor('#16213e')
        for i, v in enumerate(success_vals):
            if v>0:
                ax1.text(i, v+0.1, str(v), ha='center', color='white', fontsize=9)

        # Ошибки
        ax2.bar(day_labels, error_vals, color='#ff006e', alpha=0.8, label='Errors')
        ax2.set_title('❌ Ошибки', color='white', fontsize=11)
        ax2.tick_params(colors='white')
        ax2.set_facecolor('#16213e')
        for i, v in enumerate(error_vals):
            if v>0:
                ax2.text(i, v+0.1, str(v), ha='center', color='white', fontsize=9)

        # Приток
        ax3.bar(day_labels, users_vals, color='#3a86ff', alpha=0.8, label='Users')
        ax3.set_title('👥 Приток пользователей', color='white', fontsize=11)
        ax3.tick_params(colors='white')
        ax3.set_facecolor('#16213e')
        for i, v in enumerate(users_vals):
            if v>0:
                ax3.text(i, v+0.1, str(v), ha='center', color='white', fontsize=9)

        for ax in [ax1, ax2, ax3]:
            ax.grid(axis='y', alpha=0.2)
            for spine in ax.spines.values():
                spine.set_color('#ffffff30')

        plt.tight_layout(rect=[0, 0, 1, 0.96])
        plt.savefig(filename, dpi=150, facecolor=fig.get_facecolor())
        plt.close()
        return filename
    except Exception as e:
        print(f"[Chart] error: {e}")
        return None

def ensure_charts_dir():
    os.makedirs("charts", exist_ok=True)
