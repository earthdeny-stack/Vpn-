from aiogram import Router, F
from aiogram.types import CallbackQuery

from ..database import get_user, get_user_keys
from ..utils.rich import profile_text
from ..keyboards import profile_kb

router = Router()

@router.callback_query(F.data == "profile")
async def profile_cb(call: CallbackQuery):
    user_id = call.from_user.id
    user = await get_user(user_id)
    if not user:
        await call.answer("Пользователь не найден", show_alert=True)
        return
    keys = await get_user_keys(user_id)
    text = profile_text(dict(user), [dict(k) for k in keys])
    await call.message.edit_text(text, reply_markup=profile_kb(), parse_mode="HTML")
    await call.answer()
