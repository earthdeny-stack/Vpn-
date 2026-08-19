from unittest.mock import AsyncMock

from app.handlers import replace_window
from app.keyboards import back_to_menu


async def test_replace_window_deletes_old_message_before_sending_new_one():
    message = AsyncMock()
    sent = object()
    message.answer.return_value = sent
    markup = back_to_menu()

    result = await replace_window(message, "Новое окно", markup)

    message.delete.assert_awaited_once_with()
    message.answer.assert_awaited_once_with("Новое окно", reply_markup=markup)
    assert result is sent
