import re
import asyncio
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple
from .ai_parser import parse_and_generate

# Регексы для валидации
CHANNEL_RE = re.compile(r'^@[\w\d_]{4,}$')
BOT_MENTION_RE = re.compile(r'^@[\w\d_]+[Bb]ot$')
TME_RE = re.compile(r'^(https?://)?t\.me/[\w\d_]+/?(?:\?.*)?$')
HTTP_RE = re.compile(r'^https?://[^\s]+$')
REF_RE = re.compile(r'.*(ref|referral|trial|invite|start=).*', re.I)

def validate_source(source: str) -> Tuple[bool, str]:
    source = source.strip()
    if not source:
        return False, "Пустая ссылка"
    if CHANNEL_RE.match(source):
        return True, "channel"
    if BOT_MENTION_RE.match(source):
        return True, "bot"
    if TME_RE.match(source):
        return True, "tme"
    if HTTP_RE.match(source):
        return True, "http"
    # Если просто юзернейм без @
    if re.match(r'^[\w\d_]{4,}$', source) and not source.startswith("http"):
        return True, "channel"
    return False, "Неверный формат. Пришли @Channel, @Bot или https://t.me/... / https://..."

def parse_list(text: str) -> List[str]:
    # Разделяем по строкам, пробелам, запятым
    candidates = re.split(r'[\n,\s]+', text)
    valid = []
    for c in candidates:
        c = c.strip().strip(',').strip()
        if not c:
            continue
        ok, _ = validate_source(c)
        if ok:
            # нормализуем: если без @ и без https, добавим @
            if not c.startswith("@") and not c.startswith("http"):
                c = "@" + c
            valid.append(c)
    # Убираем дубликаты сохраняя порядок
    seen = set()
    uniq = []
    for v in valid:
        if v not in seen:
            seen.add(v)
            uniq.append(v)
    return uniq

async def activate_trial(source: str, user_id: int = 0) -> Dict[str, Any]:
    """
    Главная функция активации.
    Использует AI парсер + генерирует подписку.
    """
    ok, typ = validate_source(source)
    if not ok:
        return {"ok": False, "error": typ, "source": source}

    try:
        result = await parse_and_generate(source)
        analysis = result.get("analysis", {})
        # Симулируем небольшую задержку для реализма
        await asyncio.sleep(1.2)

        # Проверяем confidence
        conf = analysis.get("confidence", 0.5)
        if conf < 0.3:
            return {"ok": False, "error": "AI не смог распознать источник как VPN trial. Попробуй другой.", "source": source, "analysis": analysis}

        ttl = analysis.get("estimated_duration_days", 7)
        # Иногда API не дает trial
        if ttl == 0:
            ttl = 3

        return {
            "ok": True,
            "source": source,
            "type": typ,
            "provider": analysis.get("provider", source),
            "subscription_link": result["subscription_link"],
            "config": result["config_data"],
            "ttl_days": ttl,
            "analysis": analysis
        }
    except Exception as e:
        return {"ok": False, "error": f"Ошибка активации: {e}", "source": source}

async def activate_batch(sources: List[str], user_id: int = 0) -> List[Dict[str, Any]]:
    results = []
    for src in sources:
        r = await activate_trial(src, user_id)
        results.append(r)
    return results
