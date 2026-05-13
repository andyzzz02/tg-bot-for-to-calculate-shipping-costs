from telebot import types
from config import BTN_HELP, BTN_BACK
from keyboards import kb_main, kb_back_help
from handlers.common import is_subscribed, require_subscribe
from utils import log_event, safe


def start(bot, db, message):
    log_event("СТАРТ", f"{message.from_user.id} /start")

    bot.clear_step_handler_by_chat_id(message.chat.id)
    try:
        bot.delete_state(message.from_user.id, message.chat.id)
    except Exception:
        pass

    db.track_user(message.from_user.id, message.from_user.username, message.from_user.first_name, "start")

    if not is_subscribed(bot, message.from_user.id):
        require_subscribe(bot, db, message)
        return None

    il = types.InlineKeyboardMarkup()
    il.add(
        types.InlineKeyboardButton("Отзывы", url="https://vk.com/topic-223295189_49612170"),
        types.InlineKeyboardButton("FAQ", url="https://telegra.ph/KAK-ZAKAZAT-TOVAR-S-POIZON95-10-02")
    )

    # ФОТО ВМЕСТО ТЕКСТА
    bot.send_photo(
        message.chat.id,
        photo="https://i.postimg.cc/NFVHdtS4/mainimageb.png",
        caption="<b>Добро пожаловать в калькулятор расчета стоимости товара с Китая!</b>",
        parse_mode="HTML",
        reply_markup=il
    )

    bot.send_message(message.chat.id, "Мне нужно:", reply_markup=kb_main())


def handle_help(bot, db, message):
    log_event("ПОМОЩЬ", f"{message.from_user.id}")
    db.track_user(message.from_user.id, message.from_user.username, message.from_user.first_name, "help")
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("Написать", url="https://t.me/chainsaw_manager"))
    bot.send_message(
        message.chat.id,
        "<b>Для получения помощи — напишите нашему менеджеру.</b>",
        reply_markup=kb,
        disable_web_page_preview=True,
        parse_mode="HTML"
    )
    bot.send_message(message.chat.id, "Нажмите «Назад» чтобы вернуться.", reply_markup=kb_back_help())


def register_start_handlers(bot, db):
    @bot.message_handler(commands=['start'])
    @safe(bot, db)
    def start_wrapper(message):
        start(bot, db, message)

    @bot.message_handler(func=lambda m: m.text == BTN_HELP)
    @safe(bot, db)
    def help_wrapper(message):
        handle_help(bot, db, message)

    @bot.message_handler(func=lambda m: m.text == BTN_BACK)
    @safe(bot, db)
    def handle_back(message):
        with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
            if data.get("tovar"):
                from handlers.calculator import ask_type
                ask_type(bot, message)
                return
        start(bot, db, message)

    @bot.message_handler(func=lambda m: m.text == "Отзывы")
    @safe(bot, db)
    def reviews_wrapper(message):
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("Перейти 🔗", url="https://vk.com/topic-223295189_49612170"))
        bot.send_message(message.chat.id, "<b>Нажмите, чтобы открыть отзывы:</b>", reply_markup=kb, parse_mode="HTML")

    @bot.message_handler(func=lambda m: m.text == "FAQ")
    @safe(bot, db)
    def faq_wrapper(message):
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("Перейти 🔗", url="https://telegra.ph/KAK-ZAKAZAT-TOVAR-S-POIZON95-10-02"))
        bot.send_message(message.chat.id, "<b>Нажмите, чтобы открыть FAQ:</b>", reply_markup=kb, parse_mode="HTML")