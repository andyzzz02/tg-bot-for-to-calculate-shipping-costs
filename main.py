#!/usr/bin/env python3
import os
import sys
import signal
import time
import atexit

import telebot
from telebot.storage import StateMemoryStorage

from config import TOKEN, BOT_QUIET, USERS_DB_FILE
from database import Database
from rate_service import load_rate, load_rate_markup, start_background_updater
from handlers.start import register_start_handlers
from handlers.calculator import register_calculator_handlers
from handlers.promo import load_promo_codes
from handlers.admin import register_admin_handlers
from utils import log_event

# Отключаем прокси
for _k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "api.telegram.org,telegram.me,t.me"

# PID файл для single instance
PID_FILE = os.getenv("BOT_PID_FILE", os.path.join("/tmp", "chainsaw_bot.pid"))


def ensure_single_instance():
    def _pid_alive(pid):
        try:
            os.kill(pid, 0)
            return True
        except Exception:
            return False

    def _kill_pid(pid):
        try:
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass
        time.sleep(1)
        if _pid_alive(pid):
            try:
                os.kill(pid, signal.SIGKILL)
            except Exception:
                pass
        return not _pid_alive(pid)

    try:
        if os.path.exists(PID_FILE):
            with open(PID_FILE, "r") as f:
                old_pid = int(f.read().strip() or 0)
            if old_pid and _pid_alive(old_pid) and old_pid != os.getpid():
                log_event("PID", f"Останавливаем старый процесс {old_pid}")
                _kill_pid(old_pid)

        with open(PID_FILE, "w") as f:
            f.write(str(os.getpid()))

        def cleanup():
            if os.path.exists(PID_FILE):
                with open(PID_FILE, "r") as f:
                    if f.read().strip() == str(os.getpid()):
                        os.remove(PID_FILE)

        atexit.register(cleanup)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: (cleanup(), os._exit(0)))
    except Exception as e:
        log_event("PID", f"Ошибка: {e}")


def main():
    ensure_single_instance()

    # Инициализация
    bot = telebot.TeleBot(
        TOKEN, 
        state_storage=StateMemoryStorage(), 
        parse_mode="HTML",
        
    )
    
    db = Database(USERS_DB_FILE)
    
    # ... остальной код без изменений
    db = Database(USERS_DB_FILE)

    # Загрузка данных
    load_rate()
    load_rate_markup()
    load_promo_codes()
    start_background_updater()

    # Регистрация хендлеров
    register_start_handlers(bot, db)
    register_calculator_handlers(bot, db)
    register_admin_handlers(bot, db)
        # ... после register_admin_handlers(bot, db) ...
    
    # ===== Обработчик проверки подписки =====
    @bot.callback_query_handler(func=lambda c: (c.data or "") == "sub:check")
    def sub_check_callback(call):
        chat_id = call.message.chat.id
        user_id = call.from_user.id
        
        from handlers.common import is_subscribed
        from keyboards import kb_subscribe
        
        if is_subscribed(bot, user_id):
            try:
                bot.delete_message(chat_id, call.message.message_id)
            except Exception:
                pass
            
            try:
                with bot.retrieve_data(user_id, chat_id) as data:
                    data.pop("sub_prompt_id", None)
            except Exception:
                pass
            
            bot.answer_callback_query(call.id, "✅ Подписка подтверждена!")
            
            # Перезапускаем бота для этого пользователя
            db.track_user(user_id, call.from_user.username, call.from_user.first_name, "start")
            bot.clear_step_handler_by_chat_id(chat_id)
            try:
                bot.delete_state(user_id, chat_id)
            except Exception:
                pass
            
            il = types.InlineKeyboardMarkup()
            il.add(
                types.InlineKeyboardButton("Отзывы", url="https://vk.com/topic-223295189_49612170"),
                types.InlineKeyboardButton("FAQ", url="https://telegra.ph/KAK-ZAKAZAT-TOVAR-S-POIZON95-10-02")
            )
            
            bot.send_message(chat_id, "<b>Добро пожаловать!</b>\n\n📦 Рассчитайте стоимость за 1 минуту\n💰 Актуальный курс ЦБ РФ", parse_mode="HTML", reply_markup=il)
            bot.send_message(chat_id, "Мне нужно:", reply_markup=kb_main())
        else:
            bot.answer_callback_query(call.id, "❌ Вы не подписаны на канал!", show_alert=True)

    # Дополнительные хендлеры
    @bot.message_handler(commands=['ping'])
    def cmd_ping(message):
        bot.send_message(message.chat.id, f"pong • users: {db.get_user_count()}")

    @bot.message_handler(func=lambda m: m.text == "Курс юаня ¥")
    def handle_rate(message):
        from rate_service import get_rate
        from utils import fmt_rate
        try:
            r = get_rate()
            bot.send_message(message.chat.id, f"<b>1 ¥ = {fmt_rate(r)} ₽</b>", parse_mode="HTML")
        except Exception:
            bot.send_message(message.chat.id, "⚠️ Не удалось получить курс")

    # Запуск
    log_event("БОТ", "Запущен", "\033[92m")
    while True:
        try:
            bot.remove_webhook()
            bot.polling(none_stop=True, skip_pending=True, timeout=60)
        except Exception as e:
            if not BOT_QUIET:
                log_event("POLL", f"{type(e).__name__}: {e}")
            time.sleep(5)


if __name__ == "__main__":
    main()