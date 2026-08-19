from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def main_menu_kb(is_admin=False):
    b = InlineKeyboardBuilder()
    b.button(text="👤 Профиль", callback_data="profile")
    b.button(text="🚀 Продолжить", callback_data="continue")
    if is_admin:
        b.button(text="👑 Админ-панель", callback_data="admin")
    b.adjust(2, 1 if is_admin else 0)
    return b.as_markup()

def back_to_main_kb():
    b = InlineKeyboardBuilder()
    b.button(text="⬅️ Назад", callback_data="main_menu")
    return b.as_markup()

def profile_kb():
    b = InlineKeyboardBuilder()
    b.button(text="🚀 Активировать еще", callback_data="continue")
    b.button(text="⬅️ Меню", callback_data="main_menu")
    b.adjust(1,1)
    return b.as_markup()

def continue_kb(favorites):
    b = InlineKeyboardBuilder()
    # Показываем только неиспользованные избранные
    for fav in favorites[:10]:
        # текст до 30 символов
        name = fav['display_name'][:25] if fav['display_name'] else fav['source'][:20]
        status_icon = "✅" if not fav['is_used'] else "❌"
        b.button(text=f"{status_icon} {name}", callback_data=f"use_fav_{fav['id']}")
    b.adjust(1)
    b.row(InlineKeyboardButton(text="🔗 Прислать свою ссылку", callback_data="send_own"))
    b.row(InlineKeyboardButton(text="📚 Все избранное", callback_data="all_favs"), InlineKeyboardButton(text="⬅️ Меню", callback_data="main_menu"))
    return b.as_markup()

def all_favs_kb(favs):
    b = InlineKeyboardBuilder()
    for fav in favs[:20]:
        icon = "✅" if not fav['is_used'] else "❌"
        txt = f"{icon} {fav['display_name'][:20]} - {fav['source'][:15]}"
        if not fav['is_used']:
            b.button(text=txt, callback_data=f"use_fav_{fav['id']}")
        else:
            b.button(text=txt, callback_data=f"info_fav_{fav['id']}")
    b.adjust(1)
    b.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="continue"))
    return b.as_markup()

def admin_kb():
    b = InlineKeyboardBuilder()
    b.button(text="📊 Статистика + графики", callback_data="admin_stats")
    b.button(text="🔐 Доверенные ссылки", callback_data="admin_links")
    b.button(text="🔑 Активные ключи", callback_data="admin_keys")
    b.button(text="📦 Избранное управление", callback_data="admin_favs")
    b.button(text="⬅️ Меню", callback_data="main_menu")
    b.adjust(2,2,1)
    return b.as_markup()

def admin_links_kb(links):
    b = InlineKeyboardBuilder()
    for l in links[:15]:
        b.button(text=f"🗑️ {l['code']} ({l['usage_count']})", callback_data=f"del_link_{l['code']}")
    b.adjust(1)
    b.row(InlineKeyboardButton(text="➕ Создать ссылку", callback_data="create_link"))
    b.row(InlineKeyboardButton(text="⬅️ Админка", callback_data="admin"))
    return b.as_markup()

def admin_keys_kb(keys):
    b = InlineKeyboardBuilder()
    for k in keys[:15]:
        b.button(text=f"❌ #{k['id']} @{k['user_id']} {k['source_link'][:12]}", callback_data=f"revoke_{k['id']}")
    b.adjust(1)
    b.row(InlineKeyboardButton(text="⬅️ Админка", callback_data="admin"))
    return b.as_markup()

def admin_favs_kb(favs):
    b = InlineKeyboardBuilder()
    for fav in favs[:15]:
        icon = "✅" if not fav['is_used'] else "❌"
        b.button(text=f"{icon} DEL #{fav['id']} {fav['source'][:15]}", callback_data=f"admin_del_fav_{fav['id']}")
    b.adjust(1)
    b.row(InlineKeyboardButton(text="⬅️ Админка", callback_data="admin"))
    return b.as_markup()

def confirm_subscribe_kb(channels):
    # Если триал бот требует подписку на каналы
    b = InlineKeyboardBuilder()
    for ch in channels:
        # ch может быть @channel или ссылка
        url = ch if ch.startswith("http") else f"https://t.me/{ch.lstrip('@')}"
        b.button(text=f"📢 {ch}", url=url)
    b.adjust(1)
    b.row(InlineKeyboardButton(text="✅ Я подписался — продолжить", callback_data="confirm_sub"))
    return b.as_markup()
