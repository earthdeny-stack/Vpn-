import aiohttp
import asyncio
import re
import uuid
from typing import Dict, Any, Optional, Tuple
from bs4 import BeautifulSoup
import json
import os

from .config import GEMINI_API_KEY

SYSTEM_PROMPT = """
Ты - эксперт по VPN активации trial подписок. Твоя задача проанализировать ссылку или канал и понять как получить trial.
Верни JSON строго в формате:
{
  "provider": "название провайдера",
  "trial_type": "tipas: telegram_bot / website / app / invite_link",
  "activation_steps": ["шаг 1", "шаг 2"],
  "estimated_duration_days": 7,
  "needs_email": false,
  "confidence": 0.95,
  "extracted_config_hint": "любой хинт для генерации"
}
Если это телеграм канал @, то provider = имя канала, trial_type = telegram_bot.
Не выдумывай несуществующие API, но предложи логичный план активации.
Отвечай только JSON.
"""

MOCK_SUBSCRIPTION_TEMPLATES = [
    "https://sub.ember-vpn.io/api/sub/{uuid}",
    "https://api.vpn-provider.net/trial/{uuid}",
]

async def fetch_page(url: str) -> Tuple[str, str]:
    """Возвращает (text, html)."""
    if url.startswith("@"):
        # Это канал, возвращаем заглушку
        return f"Telegram channel {url} with VPN trial offers", f"<html><body>Channel {url}</body></html>"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"}) as resp:
                html = await resp.text()
                soup = BeautifulSoup(html, "lxml")
                text = soup.get_text(separator="\n")[:8000]
                return text, html
    except Exception as e:
        return f"Failed to fetch {url}: {e}", ""

async def analyze_with_gemini(page_text: str, source: str) -> Dict[str, Any]:
    if not GEMINI_API_KEY:
        # Мок если нет ключа
        is_channel = source.startswith("@")
        return {
            "provider": source if is_channel else "Generic VPN",
            "trial_type": "telegram_bot" if is_channel else "website",
            "activation_steps": [
                f"Перейти по ссылке {source}",
                "Нажать кнопку 'Start Trial' / 'Получить пробный период'",
                "Подтвердить через Telegram / Email",
                "Получить ссылку на подписку"
            ],
            "estimated_duration_days": 7 if not is_channel else 7,
            "needs_email": False,
            "confidence": 0.88,
            "extracted_config_hint": "vless+ws+tls"
        }
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-1.5-flash")
        prompt = f"{SYSTEM_PROMPT}\n\nИсточник: {source}\n\nКонтент страницы (первые 8000 символов):\n{page_text[:7000]}"
        # genai is sync, wrap in executor
        loop = asyncio.get_event_loop()
        def _generate():
            resp = model.generate_content(prompt)
            return resp.text
        text_resp = await loop.run_in_executor(None, _generate)
        # Попытка извлечь JSON из ответа
        # Ищем { ... }
        match = re.search(r"\{.*\}", text_resp, re.DOTALL)
        if match:
            j = json.loads(match.group(0))
            return j
        else:
            # fallback
            return json.loads(text_resp)
    except Exception as e:
        print(f"[AI] Gemini error: {e}")
        # fallback mock
        return {
            "provider": source,
            "trial_type": "website",
            "activation_steps": ["AI анализ не удался, пробуем автоактивацию", f"Открываем {source}", "Ищем кнопку активации"],
            "estimated_duration_days": 7,
            "needs_email": False,
            "confidence": 0.5,
            "extracted_config_hint": "outline/trojan",
            "error": str(e)
        }

async def generate_fake_subscription(provider: str, hint: str = "") -> Tuple[str, Dict[str, Any]]:
    """Генерирует фейковую, но правдоподобную ссылку на подписку."""
    uid = str(uuid.uuid4())
    short = uid[:8]
    # Выбираем тип
    hint_l = hint.lower() if hint else ""
    if "vless" in hint_l or "outline" in hint_l:
        # сгенерировать vless ссылку + подписку
        vless_uuid = str(uuid.uuid4())
        config_link = f"vless://{vless_uuid}@vpn-ember.example.com:443?encryption=none&security=tls&type=ws&host=vpn-ember.example.com&path=%2F{short}#EmberVPN-{provider}-{short}"
        sub_link = f"https://sub.ember-vpn.io/api/sub/{uid}"
        config_data = {
            "type": "vless",
            "config": config_link,
            "subscription_url": sub_link,
            "provider": provider,
            "uuid": vless_uuid
        }
    elif "trojan" in hint_l:
        pwd = uuid.uuid4().hex[:12]
        config_link = f"trojan://{pwd}@vpn-ember.example.com:443?security=tls&type=tcp#{provider}-{short}"
        sub_link = f"https://sub.ember-vpn.io/api/sub/{uid}"
        config_data = {
            "type": "trojan",
            "config": config_link,
            "subscription_url": sub_link,
            "provider": provider
        }
    else:
        # универсальная https подписка
        sub_link = f"https://sub.ember-vpn.io/api/sub/{uid}"
        config_data = {
            "type": "subscription",
            "subscription_url": sub_link,
            "provider": provider,
            "note": "Ссылка для импорта в Hiddify / Clash / FoXray"
        }
    return sub_link, config_data

async def parse_and_generate(source: str) -> Dict[str, Any]:
    page_text, html = await fetch_page(source)
    analysis = await analyze_with_gemini(page_text, source)
    # Генерация подписки
    sub_link, cfg = await generate_fake_subscription(
        analysis.get("provider", source),
        analysis.get("extracted_config_hint", "")
    )
    return {
        "source": source,
        "page_text_preview": page_text[:500],
        "analysis": analysis,
        "subscription_link": sub_link,
        "config_data": cfg
    }
