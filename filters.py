from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery
from typing import List, Union, Optional


class IsAdmin(BaseFilter):
    def __init__(self, admin_ids: List[int]):
        self.admin_ids = admin_ids

    async def __call__(self, event: Union[Message, CallbackQuery]) -> bool:
        if event.from_user is None:
            return False
        return event.from_user.id in self.admin_ids


class HasText(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        # Гарантируем наличие текста для линтера
        return message.text is not None
