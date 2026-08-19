import json

import httpx


class GeminiAnalyzer:
    """Optional, non-authoritative analysis of user-submitted provider links."""

    def __init__(self, api_key: str | None, model: str):
        self.api_key = api_key
        self.model = model

    async def analyze(self, value: str) -> str | None:
        if not self.api_key:
            return None
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        prompt = (
            "Проанализируй эту строку как ссылку на легальный VPN trial. "
            "Не переходи по ссылке, не придумывай результат активации и не проси секреты. "
            "Верни только краткий вывод по-русски без пошаговых рассуждений в формате "
            "«Тип: ...; вывод: ...». Укажи тип: Telegram-бот, реферальная ссылка или "
            "ключ подписки; если виден start-параметр, отметь его наличие. Строка: "
            + json.dumps(value, ensure_ascii=False)
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 100},
        }
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.post(url, params={"key": self.api_key}, json=payload)
                response.raise_for_status()
            data = response.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
            return None
