"""
Rich Message templates - HTML + эмодзи
"""
from datetime import datetime
import html

def esc(t): 
    return html.escape(t) if t else ""

def welcome_message(name: str, trusted: bool = False):
    if trusted:
        return (
            f"⚡️ <b>Добро пожаловать в Ember VPN Activator, {esc(name)}!</b>\n\n"
            f"🔓 <i>Вы вошли по доверенной ссылке.</i>\n\n"
            f"┌ <b>Что я умею:</b>\n"
            f"├ 🔍 Активирую TRIAL подписки на VPN\n"
            f"├ 🤖 Использую <b>Gemini AI</b> для анализа\n"
            f"├ 📦 Беру VPN из <b>Избранного</b> или твою ссылку\n"
            f"└ 🚀 Выдаю готовую ссылку на подписку\n\n"
            f"👇 <b>Выбери действие:</b>"
        )
    else:
        return (
            f"🛡️ <b>Ember VPN Activator</b>\n\n"
            f"Привет, {esc(name)}!\n\n"
            f"⚠️ Доступ ограничен.\n"
            f"Для входа нужно:\n"
            f"• Перейти по доверенной ссылке вида <code>t.me/bot?start=Admin1</code>\n"
            f"• Или ввести пароль доступа\n\n"
            f"🔑 <b>Введи пароль:</b>"
        )

def password_ok():
    return (
        f"✅ <b>Пароль принят!</b>\n\n"
        f"🔥 Добро пожаловать в систему.\n"
        f"Теперь у тебя доступ к активации trial VPN через AI.\n\n"
        f"👇 Что делаем дальше?"
    )

def password_fail():
    return (
        f"❌ <b>Неверный пароль</b>\n\n"
        f"Попробуй еще раз. Подсказка: <code>Ember14</code> 😉\n\n"
        f"Или попроси доверенную ссылку у админа."
    )

def main_menu():
    return (
        f"⚡️ <b>Главное меню</b>\n\n"
        f"┌ 🧠 <b>AI-движок:</b> Gemini 1.5 Flash\n"
        f"├ 📡 <b>Режим:</b> Trial Activator\n"
        f"└ 🔗 <b>Поддержка:</b> @bot, @channel, ref-ссылки\n\n"
        f"Выбери раздел:"
    )

def profile_text(user, keys):
    from datetime import datetime
    total = len(keys)
    active = [k for k in keys if k['status'] == 'active']
    expired = total - len(active)
    txt = (
        f"👤 <b>Профиль — {esc(user['full_name'] or 'User')}</b>\n"
        f"🆔 <code>{user['user_id']}</code> | @{esc(user['username'] or 'скрыт')}\n"
        f"{'🔓 Доверенный' if user['is_trusted'] else '🔑 По паролю' if user['is_authed_password'] else '⚠️ Гость'}\n"
        f"<b>────────────────────</b>\n"
        f"📊 <b>Статистика:</b>\n"
        f"├ 🔑 Всего ключей: <b>{total}</b>\n"
        f"├ ✅ Активных: <b>{len(active)}</b>\n"
        f"├ ⏳ Истекших/отозванных: {expired}\n"
        f"└ 📅 В системе с: {user['created_at'][:10] if user['created_at'] else '?'}\n"
    )
    if active:
        txt += f"\n<b>🔥 Твои активные триалы:</b>\n"
        for k in active[:5]:
            try:
                exp = datetime.fromisoformat(k['expires_at'])
                now = datetime.utcnow()
                delta = exp - now
                days = delta.days
                hours = delta.seconds // 3600
                if days < 0:
                    left = "истёк"
                elif days == 0:
                    left = f"{hours}ч"
                else:
                    left = f"{days}д {hours}ч"
                sub = esc((k['subscription_link'] or '')[:60])
                provider = esc(k['source_link'][:30])
                txt += f"├─ <b>{provider}</b>\n│  └ ⏰ осталось: <code>{left}</code> | <code>#{k['id']}</code>\n"
            except:
                txt += f"├─ key #{k['id']} — {esc(k['source_link'][:20])}\n"
        if len(active) > 5:
            txt += f"└ ...и еще {len(active)-5}\n"
    else:
        txt += "\n<i>У тебя пока нет активных ключей. Жми «Продолжить» чтобы активировать!</i>"
    return txt

def continue_intro(fav_count: int):
    return (
        f"🚀 <b>Активация TRIAL VPN</b>\n\n"
        f"Я могу:\n"
        f"1️⃣ Взять VPN из <b>Избранного</b> — <code>{fav_count} доступно</code>\n"
        f"2️⃣ Активировать по твоей ссылке:\n"
        f"   • <code>@VPNbot</code> — триал бот\n"
        f"   • <code>@channel</code> — канал с VPN\n"
        f"   • <code>https://t.me/bot?start=refXXX</code> — реф ссылка\n"
        f"   • <code>https://vpn.com/trial?ref=...</code> — сайт\n\n"
        f"🧠 AI сам поймет тип, подпишется на требуемые каналы если нужно, и вытащит триал.\n\n"
        f"👇 Выбери вариант или просто пришли ссылку/список:"
    )

def favorite_item_text(fav, idx: int):
    status = "✅ Доступен" if not fav['is_used'] else f"❌ Использован @{esc(fav['used_by_username'] or 'user')}"
    return (
        f"{'🔹' if not fav['is_used'] else '🔸'} <b>{idx}. {esc(fav['display_name'])}</b>\n"
        f"   └ {esc(fav['source'])} — {status}\n"
    )

def activation_progress(source: str):
    return (
        f"⚙️ <b>Активирую trial...</b>\n\n"
        f"🔗 Источник: <code>{esc(source)}</code>\n"
        f"├ 🧠 Анализирую через <b>Gemini AI</b>\n"
        f"├ 📡 Проверяю тип: @bot / @channel / ref\n"
        f"├ 🔍 Ищу кнопку TRIAL...\n"
        f"└ ⏳ Генерирую подписку"
    )

def activation_success(data: dict):
    analysis = data.get('analysis', {})
    steps = "\n".join([f"   {i+1}. {esc(s)}" for i, s in enumerate(analysis.get('activation_steps', [])[:4])])
    return (
        f"✅ <b>TRIAL Успешно активирован!</b>\n\n"
        f"┌ <b>Провайдер:</b> {esc(data.get('provider','VPN'))}\n"
        f"├ <b>Источник:</b> <code>{esc(data.get('source',''))}</code>\n"
        f"├ <b>Тип:</b> {esc(data.get('type',''))} | AI conf: {analysis.get('confidence',0):.2f}\n"
        f"├ <b>Срок:</b> {data.get('ttl_days',7)} дней\n"
        f"└ <b>Статус:</b> 🟢 Активен\n\n"
        f"🧠 <b>Как активировал AI:</b>\n{steps}\n\n"
        f"🔗 <b>Твоя подписка:</b>\n"
        f"<code>{esc(data.get('subscription_link',''))}</code>\n\n"
        f"📋 <b>Конфиг:</b>\n<code>{esc(str(data.get('config',{}).get('config','') or data.get('config',{}).get('subscription_url',''))[:400])}</code>\n\n"
        f"💡 Импортируй в <b>Hiddify / FoXray / Streisand / Clash</b>\n"
        f"⚠️ Сохрани — показать снова можно в профиле."
    )

def activation_fail(source: str, error: str):
    return (
        f"❌ <b>Не удалось активировать</b>\n\n"
        f"🔗 <code>{esc(source)}</code>\n"
        f"📛 Ошибка: <i>{esc(error)}</i>\n\n"
        f"Попробуй:\n"
        f"• Проверить что ссылка рабочая и ведет на VPN триал\n"
        f"• Прислать @bot / @channel / реф ссылку\n"
        f"• Или выбрать вариант из Избранного"
    )

def custom_sent_to_fav(source: str):
    return (
        f"📤 <b>Твой вариант отправлен в Избранное!</b>\n\n"
        f"🔗 {esc(source)}\n\n"
        f"Теперь другие пользователи тоже смогут им пользоваться.\n"
        f"Когда его используют — я допишу ❌ и юзернейм."
    )

def trusted_link_created(code: str, bot_username: str):
    link = f"https://t.me/{bot_username}?start={code}"
    return (
        f"🔐 <b>Доверенная ссылка создана</b>\n\n"
        f"🏷️ Код: <code>{esc(code)}</code>\n"
        f"🔗 Ссылка: {esc(link)}\n\n"
        f"Отправь её пользователю. При старте по ней он сразу получит доступ."
    )

def admin_intro(counts):
    users_total, active_keys, succ, err = counts
    return (
        f"👑 <b>Админ-панель</b> — Ember VPN\n\n"
        f"┌ 📊 <b>Общая статистика:</b>\n"
        f"├ 👥 Юзеров: <b>{users_total}</b>\n"
        f"├ 🔑 Активных ключей: <b>{active_keys}</b>\n"
        f"├ ✅ Успешных активаций: <b>{succ}</b>\n"
        f"└ ❌ Ошибок: <b>{err}</b>\n\n"
        f"📈 Графики ниже показывают динамику за 7 дней.\n"
        f"Выбери действие:"
    )
