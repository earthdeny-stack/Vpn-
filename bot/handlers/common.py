from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from ..database import is_authorized
from ..config import ADMIN_ID

router = Router()

@router.message(F.text)
async def fallback(message: Message, state: FSMContext):
    # Если юзер в состоянии ожидания ссылки, это уже обработано в continue_flow
    # Если не авторизован
    current = await state.get_state()
    if current:
        return
    uid = message.from_user.id
    if not await is_authorized(uid) and uid != ADMIN_ID:
        await message.answer("🔐 Используй /start и введи пароль Ember14 или перейди по доверенной ссылке")
        return
    # Иначе подсказка
    if len(message.text) > 3:
        # Попытка автоматически как ссылку
        from ..vpn_activator import validate_source
        ok, _ = validate_source(message.text.strip().split()[0])
        if ok:
            await message.answer("🚀 Чтобы активировать, нажми «Продолжить» в меню /menu и потом пришли ссылку. Я так пойму что это VPN.")
            return
    await message.answer("👋 Используй /menu чтобы открыть главное меню.")
