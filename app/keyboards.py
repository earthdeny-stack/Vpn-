from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="👤 Профиль", callback_data="profile")],
        [InlineKeyboardButton(text="🚀 Продолжить", callback_data="continue")],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton(text="🛡 Админ-панель", callback_data="admin")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def continue_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⭐ Вариант из базы", callback_data="catalog")],
            [InlineKeyboardButton(text="➕ Предложить свой", callback_data="submit")],
            [InlineKeyboardButton(text="‹ Назад", callback_data="menu")],
        ]
    )


def back_to_continue() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="‹ Назад", callback_data="continue")],
        ]
    )


def back_to_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="‹ Назад", callback_data="menu")],
        ]
    )


def catalog_keyboard(sources: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for source in sources:
        label = source["value"]
        if len(label) > 38:
            label = label[:35] + "…"
        builder.button(text=f"🔐 {label}", callback_data=f"claim:{source['id']}")
    builder.button(text="« Назад", callback_data="continue")
    builder.adjust(1)
    return builder.as_markup()


def admin_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📊 Метрики", callback_data="admin:metrics")],
            [InlineKeyboardButton(text="➕ Добавить VPN", callback_data="admin:add")],
            [InlineKeyboardButton(text="🔗 Создать доверенную ссылку", callback_data="admin:invite")],
            [InlineKeyboardButton(text="🗑 Удалить ссылку", callback_data="admin:invite_delete")],
            [InlineKeyboardButton(text="⛔ Закрыть trial", callback_data="admin:close")],
            [InlineKeyboardButton(text="« В меню", callback_data="menu")],
        ]
    )
