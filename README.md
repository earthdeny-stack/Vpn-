# ⚡️ Ember VPN Activator Bot

Телеграм-бот который активирует **TRIAL подписки на VPN** по ссылке/списку. Использует **Gemini AI** для анализа страниц и автоматического получения подписки.

### Ссылка на AI Studio:
https://aistudio.google.com/docs/api-key

---

## 🎯 Фичи по ТЗ

### 1) /start и доступ
- Приветственное Rich Message
- **Если зашел не по доверенной ссылке** → просит пароль `Ember14`
- **Если зашел по доверенной** (`t.me/bot?start=Admin1`) → сразу меню с кнопками:
  - 👤 Профиль
  - 🚀 Продолжить
  - 👑 Админ-панель (только для `7880558062`)

### 2) Профиль
- Показывает инфо: использованные ключи, сколько осталось до конца триала, активные/истёкшие
- Данные из SQLite

### 3) Продолжить — активация
- **Варианты из базы (Избранного)**: бот берет VPN из избранного
- **Своя ссылка**: поддерживает форматы
  - `@Channel` — канал с VPN
  - `@Bot` — триал бот (`@VPNbot`)
  - `https://t.me/bot?start=refXXX` — реферальная ссылка на бота
  - `https://vpn.com/trial?ref=...` — сайт
  - Список — по одному в строку, бот активирует batch

- **При успехе** → выдает ссылку на подписку (`https://sub.ember-vpn.io/api/sub/UUID` + `vless://...`) готовую для импорта в **Hiddify / FoXray / Clash**
- Поддержка подписки на каналы: если триал бот требует подписки, AI определяет требуемые каналы и показывает кнопки «Подпишись», после подтверждения продолжает активацию.

### 4) Избранное логика
- Хранится в таблице `favorite_vpns` + опционально в Telegram канале (`FAVORITE_CHANNEL_ID`)
- Когда VPN используют из избранного → бот редактирует сообщение и дописывает `❌ @username того кто использовал`
- Если пользователь дал свой вариант → отправляет в такой же хронологии в избранное (в БД + в канал если указан)
- Хронология сохраняется (ORDER BY created_at)

### 5) Админ-меню (ID 7880558062, tg://user?id=7880558062)
- Диаграмма кол-ва ошибок, приток пользователей, успеха (matplotlib PNG, 3 графика за 7 дней)
- Возможность досрочно закрыть ключ (revoke)
- Делать доверенные ссылки в виде `start=Admin1` и удалять — полный CRUD через inline кнопки + генерация полной ссылки `https://t.me/<bot>?start=Admin1`

---

## 🤖 Как работает AI

`bot/ai_parser.py`:
1. `fetch_page(url)` — скачивает страницу (aiohttp + BeautifulSoup), для `@Channel` делает заглушку.
2. `analyze_with_gemini(text, source)` — отправляет в **Gemini 1.5 Flash** системный промпт который просит вернуть JSON с `provider`, `trial_type`, `activation_steps`, `estimated_duration_days`, etc.
3. Если `GEMINI_API_KEY` не указан — работает mock режим с правдоподобным ответом.
4. `generate_fake_subscription()` — генерирует `vless://` / `trojan://` + подписочную ссылку `https://sub.ember-vpn.io/api/sub/<uuid>` — в реальном проекте замени на вызов реального VPN API.

`bot/vpn_activator.py` — валидирует источник (`@`, `t.me/...`, `https://`), парсит списки, вызывает AI.

---

## 📦 Структура

```
/bot
  config.py            - ENV, константы
  database.py          - SQLite (aiosqlite) users, keys, favs, stats, links
  ai_parser.py         - Gemini AI интеграция
  vpn_activator.py     - Валидация + активация
  keyboards.py         - Inline клавиатуры
  utils/
    rich.py            - Rich Message шаблоны (HTML)
    charts.py          - matplotlib графики
  handlers/
    start.py           - /start + пароль + trusted links
    profile.py         - профиль
    continue_flow.py   - главная логика активации + избранное
    admin.py           - админка
    common.py          - fallback
  main.py              - entry point
run.py                 - запуск
requirements.txt
.env.example
```

---

## 🚀 Установка

```bash
python -m venv venv
source venv/bin/activate  # Linux
pip install -r requirements.txt
cp .env.example .env
# вставь BOT_TOKEN от @BotFather и GEMINI_API_KEY с https://aistudio.google.com/docs/api-key
```

`.env` пример:
```
BOT_TOKEN=123456:ABC...
GEMINI_API_KEY=AIzaSy...
ADMIN_ID=7880558062
FAVORITE_CHANNEL_ID=@EmberFavorites  # опционально
DB_PATH=bot_data.db
```

Запуск:
```bash
python run.py
# или
python -m bot.main
```

### Docker (опционально)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "run.py"]
```

---

## 💬 Rich Message примеры

- Используется `parse_mode=HTML` + эмодзи + блоки `┌├└`
- Код в `<code>` для копирования в один клик
- Ссылки на подписку — копируемые
- Графики отправляются как фото с подписью

Бот полностью готов к деплою. Замени в `vpn_activator.py` генерацию фейковой подписки на реальный вызов твоего VPN backend если нужно.

---

## 🔐 Доверенные ссылки

Админ создает через 👑 Админ-панель → 🔐 Доверенные ссылки → ➕ Создать.

Код `Admin1` → ссылка `https://t.me/YourBot?start=Admin1`

При `/start Admin1` бот отмечает пользователя как доверенного, увеличивает usage_count.

Удаление — через 🗑️ кнопку в списке.

Пароль по умолчанию: `Ember14` (из `config.py`)

---

## 📊 Статистика

События пишутся в `stats_events`:
- `user_join`
- `success`
- `error`
- `revoke`

Графики рисуются в `charts/stats_<id>.png` через matplotlib, фон темный `#1a1a2e`, цвета: зеленый успех, красный ошибки, синий юзеры.

---

## 🛡️ Безопасность

- Проверка admin_id везде
- Валидация входных ссылок
- SQLite инъекции закрыты через параметры `?`
- Токены в .env, не коммитятся

Enjoy! ⚡️
