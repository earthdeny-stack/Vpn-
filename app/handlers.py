from __future__ import annotations

import html
import logging
import secrets
from datetime import UTC, datetime

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    ErrorEvent,
    InlineKeyboardMarkup,
    Message,
)
from telethon.errors import RPCError

from .ai import GeminiAnalyzer
from .charts import metrics_chart
from .config import Settings
from .db import Database
from .favorites import FavoritesService
from .keyboards import (
    admin_menu,
    back_to_continue,
    back_to_menu,
    catalog_keyboard,
    continue_menu,
    main_menu,
)
from .states import Access, AdminAddSource, AdminClose, AdminInvite, Submission
from .utils import make_invite_code, parse_provider_list, safe_username

logger = logging.getLogger(__name__)
router = Router()

WELCOME = (
    "<b>🔥 VPN Trial Hub</b>\n\n"
    "Здесь можно получить доступный trial-вариант, посмотреть активные ключи "
    "или предложить VPN-бота/реферальную ссылку.\n\n"
    "<i>Используйте сервис только законно и соблюдайте правила провайдера.</i>"
)


def deps(container: dict) -> tuple[Database, Settings, GeminiAnalyzer]:
    return container["db"], container["settings"], container["ai"]


async def show_menu(target: Message, settings: Settings) -> None:
    await target.answer(WELCOME, reply_markup=main_menu(target.from_user.id == settings.admin_id))


async def replace_window(
    message: Message, text: str, reply_markup: InlineKeyboardMarkup
) -> Message:
    """Delete the previous bot window and send a fresh one in the same chat."""
    await message.delete()
    return await message.answer(text, reply_markup=reply_markup)


async def ensure_callback_access(call: CallbackQuery, db: Database, settings: Settings) -> bool:
    if call.from_user.id == settings.admin_id or await db.is_authorized(call.from_user.id):
        return True
    await call.answer("Сначала выполните /start и войдите.", show_alert=True)
    return False


@router.message(CommandStart())
async def start(message: Message, state: FSMContext, command: CommandObject, container: dict) -> None:
    db, settings, _ = deps(container)
    user = message.from_user
    is_new = await db.upsert_user(user.id, user.username, user.full_name)
    if is_new:
        await db.event("join", user.id)

    args = getattr(command, "args", None)
    trusted = bool(args and await db.consume_invite(args.strip()))
    if user.id == settings.admin_id or trusted or await db.is_authorized(user.id):
        await db.authorize(user.id)
        await state.clear()
        await show_menu(message, settings)
        return

    await state.set_state(Access.password)
    await message.answer(
        "<b>🔒 Закрытый доступ</b>\n\n"
        "Вы перешли не по доверенной ссылке. Отправьте пароль доступа."
    )


@router.message(Access.password)
async def check_password(message: Message, state: FSMContext, container: dict) -> None:
    db, settings, _ = deps(container)
    candidate = message.text or ""
    if not secrets.compare_digest(candidate, settings.access_password):
        await db.event("error", message.from_user.id, "invalid_password")
        await message.answer("❌ Неверный пароль. Попробуйте ещё раз или используйте /start.")
        return
    await db.authorize(message.from_user.id)
    await state.clear()
    await message.answer("✅ <b>Доступ подтверждён.</b>")
    await show_menu(message, settings)


@router.callback_query(F.data == "menu")
async def menu_callback(call: CallbackQuery, state: FSMContext, container: dict) -> None:
    db, settings, _ = deps(container)
    if not await ensure_callback_access(call, db, settings):
        return
    await state.clear()
    await call.answer()
    await replace_window(
        call.message, WELCOME, main_menu(call.from_user.id == settings.admin_id)
    )


@router.callback_query(F.data == "profile")
async def profile(call: CallbackQuery, container: dict) -> None:
    db, settings, _ = deps(container)
    if not await ensure_callback_access(call, db, settings):
        return
    trials = await db.user_trials(call.from_user.id)
    now = datetime.now(UTC)
    lines = ["<b>👤 Ваш профиль</b>", "", f"Использовано вариантов: <b>{len(trials)}</b>"]
    if not trials:
        lines.append("\n<i>Активных trial пока нет.</i>")
    for trial in trials[:8]:
        expires = datetime.fromisoformat(trial["expires_at"])
        active = trial["status"] == "active" and expires > now
        if active:
            seconds = int((expires - now).total_seconds())
            remain = f"{seconds // 86400} д. {(seconds % 86400) // 3600} ч."
            marker = "🟢"
        else:
            remain = "завершён"
            marker = "⚫"
        value = html.escape(trial["value"])
        lines.append(f"\n{marker} <b>Trial #{trial['id']}</b> — {remain}\n<code>{value}</code>")
    await call.answer()
    await replace_window(call.message, "\n".join(lines), back_to_menu())


@router.callback_query(F.data == "continue")
async def continue_flow(call: CallbackQuery, state: FSMContext, container: dict) -> None:
    db, settings, _ = deps(container)
    if not await ensure_callback_access(call, db, settings):
        return
    await state.clear()
    await call.answer()
    await replace_window(
        call.message,
        "<b>🚀 Выберите способ</b>\n\n"
        "Возьмите свободный вариант из базы или пришлите свой <code>@bot</code>, "
        "Telegram deep-link либо реферальную ссылку.",
        continue_menu(),
    )


@router.callback_query(F.data == "catalog")
async def catalog(call: CallbackQuery, container: dict) -> None:
    db, settings, _ = deps(container)
    if not await ensure_callback_access(call, db, settings):
        return
    sources = await db.available_sources()
    if not sources:
        await call.answer("Свободных вариантов пока нет.", show_alert=True)
        return
    await call.answer()
    await replace_window(
        call.message,
        "<b>⭐ Доступные варианты</b>\n\n"
        "Выберите один. Получение атомарное: один вариант — одному пользователю.",
        catalog_keyboard(sources),
    )


@router.callback_query(F.data.startswith("claim:"))
async def claim(call: CallbackQuery, container: dict) -> None:
    db, settings, _ = deps(container)
    favorites: FavoritesService = container["favorites"]
    if not await ensure_callback_access(call, db, settings):
        return
    try:
        source_id = int(call.data.split(":", 1)[1])
    except (ValueError, IndexError):
        await call.answer("Некорректный вариант.", show_alert=True)
        return
    source, trial_id = await db.claim_source(source_id, call.from_user.id, settings.trial_duration_hours)
    if not source:
        await call.answer("Этот вариант уже забрали. Выберите другой.", show_alert=True)
        return

    username = safe_username(call.from_user.username, call.from_user.id)
    if favorites.enabled and source.get("favorites_message_id"):
        card = (
            f"<b>VPN-вариант #{source_id}</b>\n"
            f"Тип: <code>{html.escape(source['kind'])}</code>\n"
            f"Значение: <code>{html.escape(source['value'])}</code>\n\n"
            f"❌ Использовал: {html.escape(username)}"
        )
        try:
            await favorites.edit(source["favorites_message_id"], card)
        except (TelegramAPIError, RPCError, RuntimeError) as exc:
            # Mirroring must not undo an already atomic claim.
            logger.warning("Could not edit favorites message: %s", exc)
            await db.event("error", call.from_user.id, "favorites_edit_failed")

    value = html.escape(source["value"])
    await call.answer("Готово")
    await replace_window(
        call.message,
        f"<b>✅ Вариант закреплён</b>\n\n"
        f"Trial: <b>#{trial_id}</b>\nСрок учёта: <b>{settings.trial_duration_hours} ч.</b>\n\n"
        f"<b>Ссылка / ключ:</b>\n<code>{value}</code>\n\n"
        "Если провайдер требует вступления в канал, Telegram покажет это при открытии. "
        "Бот не вступает в каналы от имени вашего аккаунта.",
        back_to_menu(),
    )


@router.callback_query(F.data == "submit")
async def submit_prompt(call: CallbackQuery, state: FSMContext, container: dict) -> None:
    db, settings, _ = deps(container)
    if not await ensure_callback_access(call, db, settings):
        return
    await state.set_state(Submission.provider)
    await call.answer()
    await replace_window(
        call.message,
        "<b>➕ Предложить вариант</b>\n\n"
        "Отправьте одним сообщением <code>@vpn_bot</code>, ссылку вида "
        "<code>https://t.me/bot?start=ref</code>, обычную реферальную ссылку или ключ подписки.\n\n"
        "Не отправляйте пароль Telegram, session-файл или код входа.",
        back_to_continue(),
    )


async def mirror_source(
    favorites: FavoritesService,
    db: Database,
    source_id: int,
    kind: str,
    value: str,
    submitter: str,
    note: str | None,
) -> None:
    if not favorites.enabled:
        return
    text = (
        f"<b>VPN-вариант #{source_id}</b>\n"
        f"Тип: <code>{html.escape(kind)}</code>\n"
        f"Значение: <code>{html.escape(value)}</code>\n"
        f"Добавил: {html.escape(submitter)}\n"
        f"Статус: ✅ свободен"
    )
    if note:
        text += f"\nAI: <i>{html.escape(note)}</i>"
    message_id = await favorites.send(text)
    if message_id is not None:
        await db.set_favorites_message(source_id, message_id)


@router.message(Submission.provider)
async def receive_submission(message: Message, state: FSMContext, container: dict) -> None:
    db, settings, analyzer = deps(container)
    favorites: FavoritesService = container["favorites"]
    parsed_items = parse_provider_list(message.text or "")
    if not parsed_items:
        await message.answer(
            "❌ Формат не распознан. Пришлите до 50 значений: @bot или по одной полной ссылке на строку."
        )
        return
    source_ids: list[int] = []
    for parsed in parsed_items:
        source_id = await db.add_source(message.from_user.id, parsed.kind, parsed.value)
        source_ids.append(source_id)
        note = await analyzer.analyze(parsed.value) if len(parsed_items) == 1 else None
        try:
            await mirror_source(
                favorites, db, source_id, parsed.kind, parsed.value,
                safe_username(message.from_user.username, message.from_user.id), note,
            )
        except (TelegramAPIError, RPCError, RuntimeError) as exc:
            logger.warning("Could not mirror source: %s", exc)
            await db.event("error", message.from_user.id, "favorites_send_failed")
    await state.clear()
    ids = ", ".join(f"#{source_id}" for source_id in source_ids)
    await message.answer(
        f"✅ <b>Добавлено вариантов: {len(source_ids)}.</b>\nID: {ids}",
        reply_markup=main_menu(message.from_user.id == settings.admin_id),
    )


async def require_admin(call: CallbackQuery, settings: Settings) -> bool:
    if call.from_user.id == settings.admin_id:
        return True
    await call.answer("Недостаточно прав.", show_alert=True)
    return False


@router.callback_query(F.data == "admin")
async def admin_panel(call: CallbackQuery, container: dict) -> None:
    _, settings, _ = deps(container)
    if not await require_admin(call, settings):
        return
    await call.message.edit_text("<b>🛡 Админ-панель</b>\n\nУправление каталогом и статистикой.", reply_markup=admin_menu())
    await call.answer()


@router.callback_query(F.data == "admin:metrics")
async def admin_metrics(call: CallbackQuery, bot: Bot, container: dict) -> None:
    db, settings, _ = deps(container)
    if not await require_admin(call, settings):
        return
    rows = await db.metrics()
    totals = await db.totals()
    image = BufferedInputFile(metrics_chart(rows), filename="metrics-14d.png")
    await bot.send_photo(
        call.from_user.id,
        image,
        caption=(
            "<b>📊 Сводка</b>\n"
            f"Пользователей: <b>{totals['users']}</b>\n"
            f"Свободно вариантов: <b>{totals['available']}</b>\n"
            f"Активных trial: <b>{totals['active']}</b>"
        ),
    )
    await call.answer()


@router.callback_query(F.data == "admin:add")
async def admin_add_prompt(call: CallbackQuery, state: FSMContext, container: dict) -> None:
    _, settings, _ = deps(container)
    if not await require_admin(call, settings):
        return
    await state.set_state(AdminAddSource.source)
    await call.message.edit_text("Отправьте <code>@bot</code>, referral/deep-link или ключ подписки.")
    await call.answer()


@router.message(AdminAddSource.source)
async def admin_add_receive(message: Message, state: FSMContext, container: dict) -> None:
    db, settings, analyzer = deps(container)
    favorites: FavoritesService = container["favorites"]
    if message.from_user.id != settings.admin_id:
        return
    parsed_items = parse_provider_list(message.text or "")
    if not parsed_items:
        await message.answer("❌ Некорректный формат или в списке больше 50 строк.")
        return
    source_ids: list[int] = []
    for parsed in parsed_items:
        source_id = await db.add_source(message.from_user.id, parsed.kind, parsed.value)
        source_ids.append(source_id)
        note = await analyzer.analyze(parsed.value) if len(parsed_items) == 1 else None
        try:
            await mirror_source(
                favorites, db, source_id, parsed.kind, parsed.value, "Администратор", note
            )
        except (TelegramAPIError, RPCError, RuntimeError) as exc:
            logger.warning("Could not mirror admin source: %s", exc)
            await db.event("error", message.from_user.id, "favorites_send_failed")
    await state.clear()
    await message.answer(
        f"✅ Добавлено вариантов: {len(source_ids)}. ID: "
        + ", ".join(f"#{source_id}" for source_id in source_ids),
        reply_markup=admin_menu(),
    )


@router.callback_query(F.data == "admin:invite")
async def admin_invite(call: CallbackQuery, bot: Bot, container: dict) -> None:
    db, settings, _ = deps(container)
    if not await require_admin(call, settings):
        return
    code = make_invite_code()
    await db.create_invite(code, settings.admin_id)
    me = await bot.get_me()
    await call.message.edit_text(
        f"<b>✅ Доверенная ссылка создана</b>\n\n"
        f"<code>https://t.me/{me.username}?start={code}</code>\n\n"
        "Ссылка многоразовая, пока администратор её не удалит.",
        reply_markup=admin_menu(),
    )
    await call.answer()


@router.callback_query(F.data == "admin:invite_delete")
async def admin_invite_delete_prompt(call: CallbackQuery, state: FSMContext, container: dict) -> None:
    db, settings, _ = deps(container)
    if not await require_admin(call, settings):
        return
    invites = await db.list_invites()
    listing = "\n".join(f"• <code>{html.escape(i['code'])}</code> — {i['use_count']} входов" for i in invites)
    await state.set_state(AdminInvite.delete)
    await call.message.edit_text("<b>Активные ссылки</b>\n" + (listing or "Нет") + "\n\nОтправьте код для удаления.")
    await call.answer()


@router.message(AdminInvite.delete)
async def admin_invite_delete(message: Message, state: FSMContext, container: dict) -> None:
    db, settings, _ = deps(container)
    if message.from_user.id != settings.admin_id:
        return
    deleted = await db.disable_invite((message.text or "").strip())
    await state.clear()
    await message.answer("✅ Ссылка удалена." if deleted else "❌ Активный код не найден.", reply_markup=admin_menu())


@router.callback_query(F.data == "admin:close")
async def admin_close_prompt(call: CallbackQuery, state: FSMContext, container: dict) -> None:
    _, settings, _ = deps(container)
    if not await require_admin(call, settings):
        return
    await state.set_state(AdminClose.trial_id)
    await call.message.edit_text("<b>Досрочное закрытие</b>\n\nОтправьте числовой ID trial.")
    await call.answer()


@router.message(AdminClose.trial_id)
async def admin_close_receive(message: Message, state: FSMContext, container: dict) -> None:
    db, settings, _ = deps(container)
    if message.from_user.id != settings.admin_id:
        return
    try:
        trial_id = int(message.text or "")
    except ValueError:
        await message.answer("❌ Нужен числовой ID.")
        return
    closed = await db.close_trial(trial_id)
    await state.clear()
    await message.answer("✅ Trial закрыт." if closed else "❌ Активный trial не найден.", reply_markup=admin_menu())


@router.message(Command("admin"))
async def admin_command(message: Message, container: dict) -> None:
    _, settings, _ = deps(container)
    if message.from_user.id != settings.admin_id:
        return
    await message.answer("<b>🛡 Админ-панель</b>", reply_markup=admin_menu())


@router.error()
async def error_handler(event: ErrorEvent, container: dict) -> bool:
    db, _, _ = deps(container)
    user_id = None
    update = event.update
    if update.message and update.message.from_user:
        user_id = update.message.from_user.id
    elif update.callback_query:
        user_id = update.callback_query.from_user.id
    logger.exception("Unhandled update error", exc_info=event.exception)
    await db.event("error", user_id, type(event.exception).__name__)
    return True
