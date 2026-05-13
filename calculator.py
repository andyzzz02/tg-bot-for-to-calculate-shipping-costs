from decimal import Decimal, InvalidOperation
from telebot import types
from telebot.handler_backends import State, StatesGroup
from config import (
    BTN_SHOES, BTN_CLOTH, BTN_OTHER, TEXT_PRICE_PROMPT,
    BASE_FEE_SHOES, BASE_FEE_CLOTH, BASE_FEE_OTHER,
    BTN_CALC, BTN_ORDER
)
from keyboards import kb_type_selection, kb_back_help, kb_promo, kb_after_total
from rate_service import get_rate
from handlers.common import step_nav, format_total_text
from handlers.start import start
from utils import log_event, calc_yuan_from_total, safe

# Глобальная переменная для БД
_calculator_db = None

def set_calculator_db(db):
    global _calculator_db
    _calculator_db = db

def get_calculator_db():
    return _calculator_db


class UserFlow(StatesGroup):
    TYPE = State()
    PRICE = State()
    PROMO = State()


def register_calculator_handlers(bot, db):
    global _calculator_db
    _calculator_db = db
    
    @bot.message_handler(func=lambda m: m.text == BTN_CALC)
    @safe(bot, db)
    def ask_type(message):
        log_event("ПОТОК", f"{message.from_user.id} нажал: {BTN_CALC}")
        _calculator_db.track_user(message.from_user.id, message.from_user.username, message.from_user.first_name, "calc_open")
        bot.set_state(message.from_user.id, UserFlow.TYPE, message.chat.id)
        bot.send_message(message.chat.id, "<b>Выберите тип товара</b>", reply_markup=kb_type_selection(), parse_mode="HTML")
        bot.register_next_step_handler(message, handle_type)

    def handle_type(message):
        txt = (message.text or "").strip()
        if step_nav(bot, message, resume_handler=handle_type, back_handler=lambda bot, m: start(bot, _calculator_db, m)):
            return

        mapping = {BTN_SHOES: "Обувь", BTN_CLOTH: "Одежда", BTN_OTHER: "Прочее"}
        if txt not in mapping:
            bot.send_message(message.chat.id, "<b>Выберите тип товара</b>", reply_markup=kb_type_selection(), parse_mode="HTML")
            bot.register_next_step_handler(message, handle_type)
            return

        with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
            data["tovar"] = mapping[txt]

        bot.set_state(message.from_user.id, UserFlow.PRICE, message.chat.id)
        bot.send_message(message.chat.id, TEXT_PRICE_PROMPT, parse_mode="HTML", reply_markup=kb_back_help())
        bot.register_next_step_handler(message, handle_price)

    def handle_price(message):
        txt = (message.text or "").strip()
        if step_nav(bot, message, resume_handler=handle_price, back_handler=lambda bot, m: ask_type(m), allow_calc=True, allow_order=True):
            return

        chat_id = message.chat.id

        # Смена типа на шаге цены
        type_map = {BTN_SHOES: "Обувь", BTN_CLOTH: "Одежда", BTN_OTHER: "Прочее"}
        if txt in type_map:
            with bot.retrieve_data(message.from_user.id, chat_id) as data:
                data["tovar"] = type_map[txt]
            bot.send_message(chat_id, TEXT_PRICE_PROMPT, parse_mode="HTML", reply_markup=kb_back_help())
            bot.register_next_step_handler(message, handle_price)
            return

        with bot.retrieve_data(message.from_user.id, chat_id) as data:
            if "tovar" not in data:
                ask_type(message)
                return
            tovar = data["tovar"]

        try:
            price_yuan = Decimal(txt.replace(",", "."))
            if price_yuan <= 0:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            bot.send_message(chat_id, TEXT_PRICE_PROMPT, parse_mode="HTML")
            bot.register_next_step_handler(message, handle_price)
            return

        # Используем глобальную БД
        _calculator_db.track_user(message.from_user.id, message.from_user.username, message.from_user.first_name, "calc_price")

        try:
            rate = get_rate()
        except Exception:
            bot.send_message(chat_id, "⚠️ Сейчас не получается получить курс ЦБ. Попробуйте позже.")
            bot.register_next_step_handler(message, handle_price)
            return

        total_rub = calc_total(price_yuan, tovar, rate)
        price_yuan_calc = calc_yuan_from_total(int(total_rub), rate)

        log_event("ИТОГ", f"{message.from_user.id} | {tovar} | {price_yuan} ¥ = {total_rub} ₽")

        bot.send_message(chat_id, format_total_text("Итого к оплате", int(total_rub), price_yuan_calc), parse_mode="HTML")

        if tovar == "Обувь":
            bot.send_message(chat_id, "🎁 При заказе кроссовок действует <b>скидка 50% на носки Nike Everyday!</b>", parse_mode="HTML")

        with bot.retrieve_data(message.from_user.id, chat_id) as data:
            data["last_total"] = int(total_rub)
            data["last_price_yuan"] = str(price_yuan_calc)
            data["last_tovar"] = tovar
            data["last_rate"] = str(rate)

        bot.set_state(message.from_user.id, UserFlow.PROMO, chat_id)
        bot.send_message(chat_id, "<b>Есть промокод? Введите его сейчас</b>\nИли нажмите «Пропустить».", parse_mode="HTML", reply_markup=kb_promo())
        
        from handlers.promo import handle_promo
        bot.register_next_step_handler(message, lambda m: handle_promo(bot, _calculator_db, m))

    def calc_total(price_yuan: Decimal, tovar: str, rate: Decimal) -> int:
        if tovar == "Обувь":
            base_fee = Decimal(str(BASE_FEE_SHOES))
        elif tovar == "Одежда":
            base_fee = Decimal(str(BASE_FEE_CLOTH))
        else:
            base_fee = Decimal(str(BASE_FEE_OTHER))

        if price_yuan < 1500:
            coef = Decimal("1.00")
        elif price_yuan < 2500:
            coef = Decimal("1.07")
        elif price_yuan < 3500:
            coef = Decimal("1.06")
        else:
            coef = Decimal("1.05")

        total = (price_yuan * rate * coef) + base_fee
        return int(total)

    @bot.message_handler(func=lambda m: m.text == BTN_ORDER)
    @safe(bot, db)
    def handle_order(message):
        log_event("ЗАКАЗ", f"{message.from_user.id} нажал: {BTN_ORDER}")
        _calculator_db.track_user(message.from_user.id, message.from_user.username, message.from_user.first_name, "order_click")
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("Написать", url="https://t.me/chainsaw_manager"))
        bot.send_message(message.chat.id, "<b>Для того, чтобы сделать заказ — напишите нашему менеджеру.</b>", reply_markup=kb, disable_web_page_preview=True, parse_mode="HTML")