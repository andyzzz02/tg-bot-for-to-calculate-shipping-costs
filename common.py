from config import CHANNEL_USERNAME, BTN_RATE, BTN_HELP, BTN_CALC, BTN_ORDER, BTN_BACK
from keyboards import kb_subscribe
from rate_service import get_rate
from utils import fmt_rate, log_event
from typing import Optional  # в начало файла


def is_subscribed(bot, user_id: int) -> bool:
    return True
    if not CHANNEL_USERNAME:
        return True
    try:
        cm = bot.get_chat_member(CHANNEL_USERNAME, user_id)
        st = getattr(cm, "status", None)
        return st in ("member", "administrator", "creator")
    except Exception:
        return False


def require_subscribe(bot, db, message) -> bool:
    if is_subscribed(bot, message.from_user.id):
        return True

    chat_id = message.chat.id
    user_id = message.from_user.id

    # Удаляем старое сообщение с подпиской
    try:
        with bot.retrieve_data(user_id, chat_id) as data:
            old_mid = data.get("sub_prompt_id")
            if old_mid:
                try:
                    bot.delete_message(chat_id, old_mid)
                except Exception:
                    pass
                data.pop("sub_prompt_id", None)
    except Exception:
        pass

    m = bot.send_message(
        chat_id,
        "<b>Чтобы пользоваться ботом, подпишись на наш канал:</b>\nhttps://t.me/chainsaw_st0re\n\n"
        "Потом нажми «Проверить подписку».",
        parse_mode="HTML",
        reply_markup=kb_subscribe(),
        disable_web_page_preview=True,
    )

    try:
        with bot.retrieve_data(user_id, chat_id) as data:
            data["sub_prompt_id"] = m.message_id
    except Exception:
        pass

    return False


def step_nav(bot, message, *, resume_handler, back_handler, allow_calc=False, allow_order=False):
    """Обрабатывает общие команды внутри шагов"""
    txt = (message.text or "").strip()

    if txt == "/start":
        from handlers.start import start
        start(bot, message)
        return True

    if txt == BTN_HELP:
        from handlers.start import handle_help
        handle_help(bot, message)
        return True

    if txt == BTN_CALC and allow_calc:
        from handlers.calculator import ask_type
        ask_type(bot, message)
        return True

    if txt == BTN_ORDER and allow_order:
        from handlers.calculator import handle_order
        handle_order(bot, message)
        return True

    if txt == BTN_BACK and back_handler is not None:
        back_handler(bot, message)
        return True

    if txt == BTN_RATE:
        log_event("ИНФО", f"{message.from_user.id} запросил курс")
        try:
            r = get_rate()
            bot.send_message(message.chat.id, f"<b>1 ¥ = {fmt_rate(r)} ₽</b>", parse_mode="HTML")
        except Exception:
            bot.send_message(message.chat.id, "⚠️ Не удалось получить курс ЦБ. Попробуйте позже.")
        bot.register_next_step_handler(message, resume_handler)
        return True

    return False


def format_total_text(label: str, total: int, price_yuan: Optional[int] = None) -> str:
    yuan_line = f"\nСтоимость товара в юанях: <b>{price_yuan} ¥</b>" if price_yuan is not None else ""
    from config import TEXT_DELIVERY
    return f"<b>{label}: {total} ₽ + доставка</b>{yuan_line}\n{TEXT_DELIVERY}"