from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import os

from ..config import ADMIN_ID
from ..database import (
    list_trusted_links, add_trusted_link, delete_trusted_link,
    list_active_keys, revoke_key, list_favorites, add_stats_event,
    get_stats, get_counts, get_user
)
from ..utils.rich import admin_intro, trusted_link_created
from ..keyboards import admin_kb, admin_links_kb, admin_keys_kb, admin_favs_kb
from ..utils.charts import generate_stats_chart

router = Router()

class AdminStates(StatesGroup):
    waiting_link_code = State()

def is_admin(uid: int): return uid == ADMIN_ID

@router.callback_query(F.data == "admin")
async def admin_cb(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("⛔ Только для админа", show_alert=True)
        return
    counts = await get_counts()
    await call.message.edit_text(admin_intro(counts), reply_markup=admin_kb(), parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data == "admin_stats")
async def admin_stats_cb(call: CallbackQuery, bot: Bot):
    if not is_admin(call.from_user.id):
        await call.answer("Нет доступа", show_alert=True)
        return
    await call.answer("Генерирую графики...")
    stats = await get_stats(days=7)
    os.makedirs("charts", exist_ok=True)
    chart_path = f"charts/stats_{call.from_user.id}.png"
    generated = await generate_stats_chart(stats, chart_path)
    counts = await get_counts()
    txt = admin_intro(counts) + "\n\n📈 <b>Диаграммы за 7 дней:</b>"
    if generated and os.path.exists(generated):
        await call.message.answer_photo(FSInputFile(generated), caption=txt, parse_mode="HTML", reply_markup=admin_kb())
        # также редактируем старое
        await call.message.edit_text("✅ Графики отправлены ниже 👇", reply_markup=admin_kb(), parse_mode="HTML")
    else:
        await call.message.edit_text(txt + "\n\n⚠️ Не удалось сгенерировать график (matplotlib ошибка)", reply_markup=admin_kb(), parse_mode="HTML")

@router.callback_query(F.data == "admin_links")
async def admin_links_cb(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Нет доступа", show_alert=True)
        return
    links = await list_trusted_links()
    txt = (
        f"🔐 <b>Доверенные ссылки</b> — {len(links)} шт\n\n"
        f"Формат: <code>t.me/YourBot?start=CODE</code>\n"
        f"Нажми на ссылку чтобы удалить.\n"
        f"Создай новую в формате <code>Admin1</code>"
    )
    await call.message.edit_text(txt, reply_markup=admin_links_kb([dict(l) for l in links]), parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data == "create_link")
async def create_link_cb(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        await call.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(AdminStates.waiting_link_code)
    await call.message.edit_text(
        "➕ <b>Создание доверенной ссылки</b>\n\n"
        "Пришли код вида <code>Admin1</code> или <code>Gift2024</code>\n"
        "Без пробелов, только буквы/цифры/_\n\n"
        "Я сделаю из него ссылку <code>t.me/bot?start=CODE</code>",
        parse_mode="HTML"
    )
    await call.answer()

@router.message(AdminStates.waiting_link_code)
async def waiting_code_msg(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return
    code = message.text.strip().split()[0]
    # валидация
    if not code or len(code) < 3 or len(code) > 32:
        await message.answer("❌ Код должен быть 3-32 символа")
        return
    # Добавляем
    await add_trusted_link(code, message.from_user.id)
    me = await bot.get_me()
    bot_username = me.username
    await message.answer(trusted_link_created(code, bot_username), parse_mode="HTML", reply_markup=admin_kb())
    await state.clear()

@router.callback_query(F.data.startswith("del_link_"))
async def del_link_cb(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Нет доступа", show_alert=True)
        return
    code = call.data.replace("del_link_", "")
    await delete_trusted_link(code)
    links = await list_trusted_links()
    await call.message.edit_text(
        f"✅ Ссылка <code>{code}</code> удалена.\n\n🔐 Всего активных: {len(links)}",
        reply_markup=admin_links_kb([dict(l) for l in links]),
        parse_mode="HTML"
    )
    await call.answer("Удалено")

@router.callback_query(F.data == "admin_keys")
async def admin_keys_cb(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Нет доступа", show_alert=True)
        return
    keys = await list_active_keys()
    txt = (
        f"🔑 <b>Активные ключи</b> — {len(keys)} шт (последние 100)\n\n"
        f"Нажми на ключ чтобы досрочно закрыть (revoke).\n\n"
    )
    for k in keys[:10]:
        txt += f"• #{k['id']} user {k['user_id']} — {k['source_link'][:20]} — {k['expires_at'][:10]}\n"
    await call.message.edit_text(txt, reply_markup=admin_keys_kb([dict(k) for k in keys]), parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data.startswith("revoke_"))
async def revoke_cb(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Нет доступа", show_alert=True)
        return
    key_id = int(call.data.replace("revoke_", ""))
    await revoke_key(key_id)
    await add_stats_event("revoke", call.from_user.id, {"key_id": key_id})
    keys = await list_active_keys()
    await call.message.edit_text(
        f"✅ Ключ #{key_id} досрочно закрыт (revoked).\n\nОсталось активных: {len(keys)}",
        reply_markup=admin_keys_kb([dict(k) for k in keys]),
        parse_mode="HTML"
    )
    await call.answer("Закрыт")

@router.callback_query(F.data == "admin_favs")
async def admin_favs_cb(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Нет доступа", show_alert=True)
        return
    favs = await list_favorites(only_unused=False)
    txt = f"📦 <b>Управление Избранным</b> — {len(favs)} шт\nНажми чтобы удалить:"
    await call.message.edit_text(txt, reply_markup=admin_favs_kb([dict(f) for f in favs]), parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data.startswith("admin_del_fav_"))
async def admin_del_fav_cb(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Нет доступа", show_alert=True)
        return
    fav_id = int(call.data.replace("admin_del_fav_", ""))
    # Удаляем из БД
    import aiosqlite
    from ..config import DB_PATH
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM favorite_vpns WHERE id=?", (fav_id,))
        await db.commit()
    favs = await list_favorites(only_unused=False)
    await call.message.edit_text(
        f"✅ Удален из избранного #{fav_id}\nОсталось: {len(favs)}",
        reply_markup=admin_favs_kb([dict(f) for f in favs]),
        parse_mode="HTML"
    )
    await call.answer("Удален")

# Команда /admin
@router.message(F.text == "/admin")
async def admin_cmd(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ только для админа")
        return
    counts = await get_counts()
    await message.answer(admin_intro(counts), reply_markup=admin_kb(), parse_mode="HTML")
