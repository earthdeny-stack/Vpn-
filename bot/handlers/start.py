from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from ..database import (
    get_user, upsert_user, set_user_trusted, set_user_authed_password,
    is_authorized, get_trusted_link, use_trusted_link, add_stats_event, get_counts
)
from ..config import PASSWORD, ADMIN_ID, BOT_USERNAME
from ..utils.rich import welcome_message, password_ok, password_fail, main_menu
from ..keyboards import main_menu_kb, back_to_main_kb

router = Router()

class AuthState(StatesGroup):
    waiting_password = State()

@router.message(CommandStart())
async def start_handler(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    username = message.from_user.username or ""
    full_name = message.from_user.full_name or ""

    await upsert_user(user_id, username, full_name)

    # Проверяем аргумент start
    payload = message.text.split(maxsplit=1)[1] if len(message.text.split()) > 1 else ""
    trusted = False
    if payload:
        # Payload может быть типа Admin1
        link = await get_trusted_link(payload.strip())
        if link:
            await set_user_trusted(user_id, payload.strip())
            await use_trusted_link(payload.strip())
            trusted = True
            await add_stats_event("user_join", user_id, {"via": f"trusted_{payload}"})
        else:
            # Если код не найден, но админ зашел без кода — он и так доверенный
            if user_id == ADMIN_ID:
                trusted = True
    else:
        # Если юзер уже авторизован
        if await is_authorized(user_id):
            trusted = True
        elif user_id == ADMIN_ID:
            trusted = True
            await set_user_trusted(user_id, "admin_auto")

    # Если не доверенный и не админ — просим пароль
    if not trusted:
        user = await get_user(user_id)
        if user and (user["is_trusted"] or user["is_authed_password"]):
            trusted = True

    if trusted:
        is_admin = user_id == ADMIN_ID
        await message.answer(
            welcome_message(full_name, True),
            reply_markup=main_menu_kb(is_admin),
            parse_mode="HTML"
        )
    else:
        await state.set_state(AuthState.waiting_password)
        await message.answer(
            welcome_message(full_name, False),
            parse_mode="HTML"
        )

@router.message(AuthState.waiting_password)
async def password_handler(message: Message, state: FSMContext):
    user_id = message.from_user.id
    if message.text.strip() == PASSWORD:
        await set_user_authed_password(user_id)
        await add_stats_event("user_join", user_id, {"via": "password"})
        await state.clear()
        is_admin = user_id == ADMIN_ID
        await message.answer(
            password_ok(),
            reply_markup=main_menu_kb(is_admin),
            parse_mode="HTML"
        )
    else:
        await message.answer(password_fail(), parse_mode="HTML")

@router.callback_query(F.data == "main_menu")
async def main_menu_cb(call: CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = call.from_user.id
    if not await is_authorized(user_id) and user_id != ADMIN_ID:
        await call.message.edit_text(welcome_message(call.from_user.full_name, False), parse_mode="HTML")
        await state.set_state(AuthState.waiting_password)
        await call.answer()
        return
    is_admin = user_id == ADMIN_ID
    await call.message.edit_text(main_menu(), reply_markup=main_menu_kb(is_admin), parse_mode="HTML")
    await call.answer()

@router.message(Command("menu"))
async def menu_cmd(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    if not await is_authorized(user_id) and user_id != ADMIN_ID:
        await message.answer("🔐 Сначала введи пароль или используй доверенную ссылку. /start")
        return
    is_admin = user_id == ADMIN_ID
    await message.answer(main_menu(), reply_markup=main_menu_kb(is_admin), parse_mode="HTML")
