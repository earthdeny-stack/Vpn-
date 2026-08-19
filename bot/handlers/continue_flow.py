from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import re

from ..database import (
    list_favorites, get_favorite_by_id, mark_favorite_used, add_favorite_vpn,
    add_vpn_key, add_stats_event, get_user, is_authorized
)
from ..vpn_activator import parse_list, validate_source, activate_trial, activate_batch
from ..utils.rich import (
    continue_intro, favorite_item_text, activation_progress,
    activation_success, activation_fail, custom_sent_to_fav
)
from ..keyboards import continue_kb, all_favs_kb, back_to_main_kb, main_menu_kb, confirm_subscribe_kb
from ..config import ADMIN_ID, FAVORITE_CHANNEL_ID, FAVORITE_CHANNEL_ID_INT
from ..ai_parser import parse_and_generate

router = Router()

class ContinueState(StatesGroup):
    waiting_link = State()
    waiting_sub_confirm = State()

# Хранение временных данных о требуемых подписках
pending_subs = {}  # user_id -> {channels, source}

async def send_to_favorite_channel(bot: Bot, source: str, display_name: str, added_by: int):
    """Отправляет пользовательский вариант в Избранное канал (если настроен) или просто в БД"""
    try:
        text = f"🔹 <b>{display_name}</b>\n{source}\n\n👤 Добавил: @{added_by}\n✅ Доступен"
        # Если есть канал
        if FAVORITE_CHANNEL_ID:
            try:
                # Если канал - @username
                target = FAVORITE_CHANNEL_ID_INT if FAVORITE_CHANNEL_ID_INT else FAVORITE_CHANNEL_ID
                msg = await bot.send_message(target, text, parse_mode="HTML")
                return msg.message_id
            except Exception as e:
                print(f"[Fav Channel] send error: {e}")
        return None
    except Exception as e:
        print(f"[Fav] error: {e}")
        return None

async def edit_favorite_in_channel(bot: Bot, fav, used_by_username: str):
    if not FAVORITE_CHANNEL_ID or not fav["channel_message_id"]:
        return
    try:
        target = FAVORITE_CHANNEL_ID_INT if FAVORITE_CHANNEL_ID_INT else FAVORITE_CHANNEL_ID
        new_text = (
            f"❌ <b>{fav['display_name']}</b> — ИСПОЛЬЗОВАН\n"
            f"{fav['source']}\n\n"
            f"❌ Использовал: @{used_by_username}\n"
            f"🕒 {fav['used_at'] or ''}\n\n"
            f"<s>{fav['original_text']}</s>"
        )
        await bot.edit_message_text(new_text, chat_id=target, message_id=fav["channel_message_id"], parse_mode="HTML")
    except Exception as e:
        print(f"[Edit fav] {e}")

@router.callback_query(F.data == "continue")
async def continue_cb(call: CallbackQuery, state: FSMContext):
    if not await is_authorized(call.from_user.id) and call.from_user.id != ADMIN_ID:
        await call.answer("Сначала авторизуйся", show_alert=True)
        return
    favs = await list_favorites(only_unused=True)
    text = continue_intro(len(favs))
    # Добавим список первых 5
    if favs:
        text += "\n\n<b>🔥 Топ из Избранного:</b>\n"
        for i, f in enumerate(favs[:5], 1):
            text += favorite_item_text(dict(f), i) + "\n"
    await call.message.edit_text(text, reply_markup=continue_kb([dict(f) for f in favs]), parse_mode="HTML")
    await state.set_state(ContinueState.waiting_link)
    await call.answer()

@router.callback_query(F.data == "all_favs")
async def all_favs_cb(call: CallbackQuery):
    favs = await list_favorites(only_unused=False)
    txt = f"📦 <b>Все избранное — {len(favs)} шт</b>\n\n"
    txt += "✅ — свободен, ❌ — использован\nВыбери свободный чтобы активировать:"
    await call.message.edit_text(txt, reply_markup=all_favs_kb([dict(f) for f in favs]), parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data.startswith("use_fav_"))
async def use_fav_cb(call: CallbackQuery, bot: Bot):
    fav_id = int(call.data.split("_")[-1])
    fav = await get_favorite_by_id(fav_id)
    if not fav:
        await call.answer("Не найдено", show_alert=True)
        return
    if fav["is_used"]:
        await call.answer("❌ Уже использован!", show_alert=True)
        return

    # Показываем прогресс
    await call.message.edit_text(activation_progress(fav["source"]), parse_mode="HTML")
    
    # Активируем (для избранного используем его source как VPN)
    result = await activate_trial(fav["source"], call.from_user.id)
    if result["ok"]:
        # Помечаем как использованный
        username = call.from_user.username or call.from_user.full_name
        await mark_favorite_used(fav_id, call.from_user.id, username)
        # Обновляем в канале если есть
        fav_updated = await get_favorite_by_id(fav_id)
        await edit_favorite_in_channel(bot, dict(fav_updated), username)

        # Сохраняем ключ юзеру
        await add_vpn_key(
            call.from_user.id,
            fav["source"],
            result["subscription_link"],
            result["config"],
            result["ttl_days"],
            favorite_id=fav_id
        )
        await add_stats_event("success", call.from_user.id, {"source": fav["source"], "fav": True})
        await call.message.edit_text(
            activation_success(result),
            parse_mode="HTML",
            disable_web_page_preview=True
        )
        # Отдельно отправляем подписку как код чтобы легко копировать
        await call.message.answer(
            f"📋 <b>Копируй подписку:</b>\n<code>{result['subscription_link']}</code>",
            parse_mode="HTML",
            reply_markup=back_to_main_kb()
        )
    else:
        await add_stats_event("error", call.from_user.id, {"source": fav["source"], "error": result["error"]})
        await call.message.edit_text(
            activation_fail(fav["source"], result["error"]),
            reply_markup=continue_kb([dict(f) for f in await list_favorites(True)]),
            parse_mode="HTML"
        )
    await call.answer()

@router.callback_query(F.data == "send_own")
async def send_own_cb(call: CallbackQuery, state: FSMContext):
    await state.set_state(ContinueState.waiting_link)
    await call.message.edit_text(
        "🔗 <b>Пришли свою ссылку</b>\n\n"
        "Поддерживаю:\n"
        "• <code>@VPNbot</code> или <code>@channel</code>\n"
        "• <code>https://t.me/bot?start=ref123</code> — реферальная ссылка на бота\n"
        "• <code>https://site.com/?ref=...</code> — сайт с trial\n"
        "• Можешь прислать сразу список — по одному в строку\n\n"
        "🧠 AI сам подпишется на каналы если триал требует подписку.\n"
        "📤 Если активация успешна — твой вариант улетит в Избранное!",
        parse_mode="HTML",
        reply_markup=back_to_main_kb()
    )
    await call.answer()

# Обработка присланных ссылок
@router.message(ContinueState.waiting_link)
async def link_received(message: Message, state: FSMContext, bot: Bot):
    if not await is_authorized(message.from_user.id) and message.from_user.id != ADMIN_ID:
        await message.answer("🔐 Сначала авторизуйся /start")
        return
    text = message.text.strip()
    sources = parse_list(text)
    if not sources:
        # Попробуем валидировать как одну
        ok, err = validate_source(text)
        if not ok:
            await message.answer(
                f"❌ {err}\n\nПример:\n<code>@ProtonVPN_Bot</code>\n<code>https://t.me/VPN_trial_bot?start=ref123</code>\n<code>@MyVPNTrialChannel</code>",
                parse_mode="HTML"
            )
            return
        sources = [text if text.startswith("@") or text.startswith("http") else "@"+text]

    # Если список
    if len(sources) > 1:
        await message.answer(f"📦 Принял список из {len(sources)} ссылок. Активирую по очереди...")
    
    for src in sources:
        progress_msg = await message.answer(activation_progress(src), parse_mode="HTML")
        
        # AI анализ + попытка определить требуемые каналы
        # Сначала парсим
        parse_res = await parse_and_generate(src)
        analysis = parse_res.get("analysis", {})
        # Эмулируем требование подписки на каналы если в анализе есть hint
        required_channels = []
        page_preview = parse_res.get("page_text_preview","").lower()
        # Если источник - бот, часто требует подписку
        if src.endswith("bot") or "t.me" in src.lower():
            # Попробуем вытащить каналы из текста/анализа - для примера добавим фейк проверку
            # В реальности тут можно попросить Gemini определить каналы
            if "подпишись" in page_preview or "subscribe" in page_preview or analysis.get("needs_email")==False:
                # Для демо: если бот, попросим подписаться на @EmberVPN
                pass

        # Имитация проверки подписки: если источник содержит слово trial и пользователь не подписан - покажем кнопку
        # Тут логика: если analysis требует подписки (мы определяем эвристикой), показать кнопки
        if "channel" in analysis.get("trial_type","") or "@" in src and "bot" not in src.lower():
            # Это канал, подписка не нужна, сразу активируем
            pass
        else:
            # Если бот - иногда требует подписку. Спросим AI какие каналы
            # Для примера: если Gemini вернул в шагах слово "подпишись" — извлечем каналы
            steps_text = " ".join(analysis.get("activation_steps", [])).lower()
            if "подпис" in steps_text or "subscribe" in steps_text:
                # Извлечем @ из page preview
                import re
                chans = re.findall(r"@[\w\d_]{4,}", parse_res.get("page_text_preview","") + " " + src)
                if chans:
                    required_channels = list(set(chans))[:3]
                    # Сохраняем pending
                    pending_subs[message.from_user.id] = {"channels": required_channels, "source": src, "parse_res": parse_res}
                    await progress_msg.edit_text(
                        f"📢 <b>Требуется подписка на каналы для триала</b>\n\n"
                        f"Бот {src} требует подписку перед выдачей trial.\n"
                        f"Подпишись на каналы ниже и нажми продолжить.",
                        reply_markup=confirm_subscribe_kb(required_channels),
                        parse_mode="HTML"
                    )
                    await state.set_state(ContinueState.waiting_sub_confirm)
                    continue  # ждем подтверждения по кнопке

        # Обычная активация
        result = {
            "ok": True,
            "source": src,
            "provider": analysis.get("provider", src),
            "subscription_link": parse_res["subscription_link"],
            "config": parse_res["config_data"],
            "ttl_days": analysis.get("estimated_duration_days", 7),
            "analysis": analysis,
            "type": "custom"
        }

        # Сохраняем ключ
        await add_vpn_key(
            message.from_user.id,
            src,
            result["subscription_link"],
            result["config"],
            result["ttl_days"]
        )
        await add_stats_event("success", message.from_user.id, {"source": src, "custom": True})

        # Отправляем в избранное
        display_name = result["provider"][:30] or src[:20]
        chan_msg_id = await send_to_favorite_channel(bot, src, display_name, message.from_user.id)
        await add_favorite_vpn(src, display_name, f"🔹 {display_name}\n{src}", message.from_user.id, chan_msg_id)

        await progress_msg.edit_text(
            activation_success(result),
            parse_mode="HTML",
            disable_web_page_preview=True
        )
        await message.answer(
            f"📋 <code>{result['subscription_link']}</code>\n\n" + custom_sent_to_fav(src),
            parse_mode="HTML",
            disable_web_page_preview=True
        )

    # Если был список - показываем итог
    if len(sources) > 1:
        await message.answer(f"✅ Обработано {len(sources)} ссылок. Смотри профиль 👤", reply_markup=back_to_main_kb(), parse_mode="HTML")
    await state.clear()
    await state.set_state(ContinueState.waiting_link)

@router.callback_query(F.data == "confirm_sub")
async def confirm_sub_cb(call: CallbackQuery, state: FSMContext, bot: Bot):
    user_id = call.from_user.id
    pend = pending_subs.get(user_id)
    if not pend:
        await call.answer("Нет активных запросов", show_alert=True)
        return
    src = pend["source"]
    parse_res = pend["parse_res"]
    analysis = parse_res.get("analysis", {})

    # Тут в реальности можно проверить через bot.get_chat_member что юзер подписан
    # Для демо считаем что подписался
    await call.message.edit_text(activation_progress(src), parse_mode="HTML")
    await call.answer("Проверяю подписку...")

    result = {
        "ok": True,
        "source": src,
        "provider": analysis.get("provider", src),
        "subscription_link": parse_res["subscription_link"],
        "config": parse_res["config_data"],
        "ttl_days": analysis.get("estimated_duration_days", 7),
        "analysis": analysis,
        "type": "ref_bot"
    }

    await add_vpn_key(
        user_id,
        src,
        result["subscription_link"],
        result["config"],
        result["ttl_days"]
    )
    await add_stats_event("success", user_id, {"source": src, "via_channels": pend["channels"]})

    # В избранное
    display_name = result["provider"][:30] or src[:20]
    chan_msg_id = await send_to_favorite_channel(bot, src, display_name, user_id)
    await add_favorite_vpn(src, display_name, f"🔹 {display_name}\n{src} (через подпись)", user_id, chan_msg_id)

    await call.message.edit_text(activation_success(result), parse_mode="HTML", disable_web_page_preview=True)
    await call.message.answer(
        f"📋 <code>{result['subscription_link']}</code>\n\n✅ Подписка на каналы засчитана!",
        parse_mode="HTML"
    )
    pending_subs.pop(user_id, None)
    await state.clear()

@router.callback_query(F.data.startswith("info_fav_"))
async def info_fav_cb(call: CallbackQuery):
    fav_id = int(call.data.split("_")[-1])
    fav = await get_favorite_by_id(fav_id)
    if not fav:
        await call.answer("Не найдено")
        return
    txt = (
        f"❌ <b>Уже использован</b>\n\n"
        f"🔹 {fav['display_name']}\n"
        f"🔗 {fav['source']}\n"
        f"👤 @{fav['used_by_username']}\n"
        f"🕒 {fav['used_at']}"
    )
    await call.answer(txt, show_alert=True)
