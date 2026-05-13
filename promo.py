from decimal import Decimal
from config import BTN_SKIP, BTN_BACK, BASE_FEE_SHOES, BASE_FEE_CLOTH, BASE_FEE_OTHER, TEXT_PRICE_PROMPT
from keyboards import kb_promo, kb_after_total, kb_back_help
from handlers.common import step_nav, format_total_text
from utils import log_event, calc_yuan_from_total

PROMO_CODES = {}


def load_promo_codes():
    import json
    from config import PROMO_CODES_FILE
    global PROMO_CODES
    try:
        with open(PROMO_CODES_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        restored = {}
        for code, sval in (raw or {}).items():
            try:
                restored[code] = Decimal(str(sval))
            except Exception:
                continue
        PROMO_CODES = restored
    except FileNotFoundError:
        pass


def save_promo_codes():
    import json
    from config import PROMO_CODES_FILE
    try:
        payload = {code: str(val) for code, val in PROMO_CODES.items()}
        with open(PROMO_CODES_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Не удалось сохранить промокоды: {e}")


def handle_promo(bot, db, message):
    chat_id = message.chat.id
    txt = (message.text or "").strip()

    # Обработка кнопки "Назад"
    if txt == BTN_BACK:
        try:
            bot.delete_state(message.from_user.id, chat_id)
        except Exception:
            pass
        # Возвращаемся к вводу цены
        bot.send_message(chat_id, TEXT_PRICE_PROMPT, parse_mode="HTML", reply_markup=kb_back_help())
        from handlers.calculator import handle_price
        bot.register_next_step_handler(message, lambda m: handle_price(m))
        return

    # Обработка навигации
    if step_nav(bot, message, 
                resume_handler=lambda m: handle_promo(bot, db, m), 
                back_handler=lambda bot, m: None,
                allow_calc=True, 
                allow_order=False):
        return

    # Пропуск промокода
    if txt == BTN_SKIP:
        with bot.retrieve_data(message.from_user.id, chat_id) as data:
            total = data.get("last_total")
            rate = Decimal(data.get("last_rate", "0")) if data.get("last_rate") else None
        price_yuan = calc_yuan_from_total(int(total), rate) if total and rate else None
        db.track_user(message.from_user.id, message.from_user.username, message.from_user.first_name, "promo_skip")
        bot.send_message(chat_id, format_total_text("Итого к оплате", total, price_yuan), parse_mode="HTML", reply_markup=kb_after_total())
        try:
            bot.delete_state(message.from_user.id, chat_id)
        except Exception:
            pass
        return

    # Проверка промокода
    code = txt.upper()
    discount = PROMO_CODES.get(code)
    
    if not discount:
        log_event("ПРОМО", f"{message.from_user.id} неверный промокод: {txt}")
        db.track_user(message.from_user.id, message.from_user.username, message.from_user.first_name, "promo_invalid")
        bot.send_message(chat_id, "<b>❌ Промокод введён неверно.</b>\n\nПовторите ввод или нажмите «Пропустить».", parse_mode="HTML", reply_markup=kb_promo())
        return

    # Применяем скидку
    with bot.retrieve_data(message.from_user.id, chat_id) as data:
        total = data.get("last_total")
        tovar = data.get("last_tovar")
        rate = Decimal(data.get("last_rate", "0")) if data.get("last_rate") else None

    if tovar == "Обувь":
        base_fee = Decimal(str(BASE_FEE_SHOES))
    elif tovar == "Одежда":
        base_fee = Decimal(str(BASE_FEE_CLOTH))
    else:
        base_fee = Decimal(str(BASE_FEE_OTHER))

    new_total = int(Decimal(total) - (base_fee * discount))
    db.track_promo_use(code, message.from_user.id, message.from_user.username)
    db.track_user(message.from_user.id, message.from_user.username, message.from_user.first_name, "promo_use")
    log_event("ПРОМО", f"{message.from_user.id} промокод: {code} | итог: {new_total} ₽")

    price_yuan = calc_yuan_from_total(new_total, rate) if rate else None
    bot.send_message(chat_id, format_total_text("Итого со скидкой", new_total, price_yuan), parse_mode="HTML", reply_markup=kb_after_total())

    try:
        bot.delete_state(message.from_user.id, chat_id)
    except Exception:
        pass


# Загружаем промокоды при импорте
load_promo_codes()