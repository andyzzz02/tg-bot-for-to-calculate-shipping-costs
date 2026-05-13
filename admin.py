import csv
import os
import json
from decimal import Decimal, InvalidOperation
from datetime import datetime
from telebot import types

from config import ADMIN_IDS, ADMIN_USERNAMES, OWNER_USERNAME, USERS_DB_FILE
from keyboards import kb_admin_panel, kb_subscribe, kb_clients_export
from handlers.common import is_subscribed, require_subscribe
from handlers.promo import PROMO_CODES, save_promo_codes, load_promo_codes
from rate_service import RATE_MARKUP_RUB, save_rate_markup
from utils import log_event, safe, fmt_rate


def is_admin(user) -> bool:
    if not ADMIN_IDS and not ADMIN_USERNAMES:
        return True
    uid = user.id
    username = (getattr(user, "username", "") or "").strip().lower().lstrip("@")
    if uid in ADMIN_IDS:
        return True
    if username and username in ADMIN_USERNAMES:
        return True
    return False


def is_owner(user) -> bool:
    username = (getattr(user, "username", "") or "").strip().lower().lstrip("@")
    return username == OWNER_USERNAME


def register_admin_handlers(bot, db):
    @bot.message_handler(commands=['admin'])
    @safe(bot, db)
    def cmd_admin(message):
        if not is_owner(message.from_user):
            bot.send_message(message.chat.id, "Недостаточно прав.")
            return
        bot.send_message(message.chat.id, "<b>Админ-панель</b>", parse_mode="HTML", reply_markup=kb_admin_panel())

    @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("adm:"))
    def admin_panel_callback(call):
        try:
            if not is_owner(call.from_user):
                bot.answer_callback_query(call.id, "Недостаточно прав.", show_alert=True)
                return

            if not is_subscribed(bot, call.from_user.id):
                bot.answer_callback_query(call.id, "Подпишись на канал", show_alert=True)
                bot.send_message(call.message.chat.id, "<b>Подпишись на канал:</b>\nhttps://t.me/chainsaw_st0re", parse_mode="HTML", reply_markup=kb_subscribe())
                return

            action = (call.data or "").split(":", 1)[1]
            chat_id = call.message.chat.id

            bot.answer_callback_query(call.id, "Ок")

            if action == "refresh":
                bot.send_message(chat_id, "<b>Админ-панель</b>\n(обновлено)", parse_mode="HTML", reply_markup=kb_admin_panel())

            elif action == "promo_stats":
                stats = db.get_promo_stats()
                if not stats:
                    bot.send_message(chat_id, "<b>Пока никто не использовал промокоды.</b>", parse_mode="HTML")
                else:
                    lines = ["<b>Статистика промокодов</b>"]
                    for code, s in stats.items():
                        lines.append(f"{code}: использований — {s.get('uses', 0)}, уникальных — {s.get('unique_users', 0)}")
                    bot.send_message(chat_id, "\n\n".join(lines), parse_mode="HTML")

            elif action == "clients":
                send_clients_summary(bot, db, chat_id)

            elif action == "clients_json":
                try:
                    with open(USERS_DB_FILE, 'rb') as f:
                        bot.send_document(chat_id, f)
                except Exception as e:
                    bot.send_message(chat_id, f"Не удалось отправить JSON: {e}")

            elif action == "clients_csv":
                export_users_csv(bot, db, chat_id)

            elif action == "top_client":
                cmd_top_client(bot, db, message)

            elif action == "broadcast":
                bot.send_message(chat_id, "<b>Рассылка</b>\n\nОтправь текст одним сообщением.\nОтмена: /cancel", parse_mode="HTML")
                bot.set_state(call.from_user.id, "BROADCAST", chat_id)
                bot.register_next_step_handler(call.message, lambda m: handle_broadcast(bot, db, m))

            elif action == "markup":
                bot.send_message(chat_id, "<b>Наценка к курсу</b>\nВведи число в рублях (0–50). Пример: <code>1.0</code>", parse_mode="HTML")
                bot.set_state(call.from_user.id, "MARKUP", chat_id)
                bot.register_next_step_handler(call.message, lambda m: handle_markup(bot, db, m))

        except Exception as e:
            try:
                bot.answer_callback_query(call.id, "Ошибка", show_alert=False)
            except Exception:
                pass

    def send_clients_summary(bot, db, chat_id):
        users = db.get_all_users()
        if not users:
            bot.send_message(chat_id, "<b>Клиентская база пуста.</b>", parse_mode="HTML")
            return

        total = len(users)
        lines = [f"<b>Клиентская база</b>: {total} чел."]
        for rec in users[:50]:
            uname = f"@{rec['username']}" if rec['username'] else rec['first_name'] or str(rec['id'])
            actions = rec.get('actions', {})
            calc = actions.get('calc_price', 0)
            orders = actions.get('order_click', 0)
            promo = actions.get('promo_use', 0)
            lines.append(f"• {uname} ({rec['id']}) — {rec['last_seen']} | calc:{calc} | order:{orders} | promo:{promo}")

        if total > 50:
            lines.append(f"…и ещё {total - 50} записей")
        bot.send_message(chat_id, "\n".join(lines), parse_mode="HTML", reply_markup=kb_clients_export())

    def export_users_csv(bot, db, chat_id):
        users = db.get_all_users()
        csv_path = "users_export.csv"
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "username", "first_name", "first_seen", "last_seen", "actions"])
            writer.writeheader()
            for rec in users:
                writer.writerow({
                    "id": rec['id'],
                    "username": rec['username'],
                    "first_name": rec['first_name'],
                    "first_seen": rec['first_seen'],
                    "last_seen": rec['last_seen'],
                    "actions": json.dumps(rec.get('actions', {}))
                })
        with open(csv_path, 'rb') as f:
            bot.send_document(chat_id, f)
        os.remove(csv_path)

    def cmd_top_client(bot, db, message):
        users = db.get_all_users()
        if not users:
            bot.send_message(message.chat.id, "<b>Клиентская база пуста.</b>", parse_mode="HTML")
            return

        def score(rec):
            return sum(rec.get('actions', {}).values())

        top = max(users, key=score)
        actions = top.get('actions', {})
        uname = f"@{top['username']}" if top['username'] else top['first_name'] or str(top['id'])
        bot.send_message(message.chat.id, f"<b>Самый активный клиент</b>\n{uname}\nДействий: {score(top)}", parse_mode="HTML")

    def handle_broadcast(bot, db, message):
        txt = (message.text or "").strip()
        if txt.lower() in {"/cancel", "cancel", "отмена"}:
            bot.send_message(message.chat.id, "Рассылка отменена.")
            try:
                bot.delete_state(message.from_user.id, message.chat.id)
            except Exception:
                pass
            return

        recipients = db.get_active_users()
        total = len(recipients)
        ok = fail = blocked = 0

        for uid in recipients:
            try:
                bot.send_message(uid, txt, parse_mode="HTML", disable_web_page_preview=True)
                ok += 1
            except Exception as e:
                if "blocked" in str(e).lower():
                    blocked += 1
                    db.mark_blocked(uid)
                else:
                    fail += 1

        bot.send_message(message.chat.id, f"<b>Рассылка завершена</b>\nУспешно: {ok}/{total}\nЗаблокировали: {blocked}\nОшибок: {fail}", parse_mode="HTML")
        try:
            bot.delete_state(message.from_user.id, message.chat.id)
        except Exception:
            pass

    def handle_markup(bot, db, message):
        raw = (message.text or "").replace(",", ".").strip()
        try:
            val = Decimal(raw)
            if val < 0 or val > 50:
                raise InvalidOperation
        except Exception:
            bot.send_message(message.chat.id, "Неверно. Пример: <code>1.0</code>", parse_mode="HTML")
            bot.register_next_step_handler(message, lambda m: handle_markup(bot, db, m))
            return

        global RATE_MARKUP_RUB
        RATE_MARKUP_RUB = val
        save_rate_markup(val)
        bot.send_message(message.chat.id, f"Наценка обновлена: <b>+{fmt_rate(val)} ₽</b>", parse_mode="HTML")
        try:
            bot.delete_state(message.from_user.id, message.chat.id)
        except Exception:
            pass

    @bot.message_handler(commands=['add_promo'])
    @safe(bot, db)
    def cmd_add_promo(message):
        if not is_admin(message.from_user):
            bot.send_message(message.chat.id, "Недостаточно прав.")
            return
        parts = (message.text or "").split()
        if len(parts) < 3:
            bot.send_message(message.chat.id, "Использование: /add_promo CODE 5")
            return
        code = parts[1].upper().strip()
        try:
            perc = Decimal(parts[2].replace(',', '.'))
            if perc <= 0 or perc >= 100:
                raise InvalidOperation
        except Exception:
            bot.send_message(message.chat.id, "Неверный процент.")
            return
        PROMO_CODES[code] = perc / Decimal("100")
        save_promo_codes()
        bot.send_message(message.chat.id, f"Промокод добавлен: {code} (скидка {perc}%)")

    @bot.message_handler(commands=['del_promo'])
    @safe(bot, db)
    def cmd_del_promo(message):
        if not is_admin(message.from_user):
            bot.send_message(message.chat.id, "Недостаточно прав.")
            return
        parts = (message.text or "").split()
        if len(parts) < 2:
            bot.send_message(message.chat.id, "Использование: /del_promo CODE")
            return
        code = parts[1].upper().strip()
        if code in PROMO_CODES:
            del PROMO_CODES[code]
            save_promo_codes()
            bot.send_message(message.chat.id, f"Промокод удалён: {code}")
        else:
            bot.send_message(message.chat.id, f"Код не найден: {code}")

    @bot.message_handler(commands=['rate_debug'])
    @safe(bot, db)
    def cmd_rate_debug(message):
        if not is_admin(message.from_user):
            return
        from rate_service import RATE_CACHE, get_rate
        bot.send_message(message.chat.id, f"Кэш: {RATE_CACHE}\nС наценкой: {get_rate()}")