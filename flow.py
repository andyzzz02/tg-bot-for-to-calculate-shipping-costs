"""Общие функции для потока калькулятора"""
from telebot.handler_backends import State, StatesGroup


class UserFlow(StatesGroup):
    TYPE = State()
    PRICE = State()
    PROMO = State()


def get_user_flow():
    return UserFlow


def clear_user_state(bot, user_id, chat_id):
    """Очищает состояние пользователя"""
    try:
        bot.delete_state(user_id, chat_id)
    except Exception:
        pass