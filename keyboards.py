from telebot import types

from config import (
    BTN_RATE, BTN_HELP, BTN_CALC, BTN_BACK, BTN_ORDER, 
    BTN_SHOES, BTN_CLOTH, BTN_OTHER, BTN_SKIP
)


def kb_main():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    
    btn_rate = types.KeyboardButton(BTN_RATE)
    btn_rate.icon_custom_emoji_id = "5431577498364158238"  # кастом-эмодзи для курса
    btn_rate.style = "primary"  # синяя
    
    btn_help = types.KeyboardButton(BTN_HELP)
    btn_help.icon_custom_emoji_id = "5465169893580086142"  # кастом-эмодзи для помощи
    
    btn_calc = types.KeyboardButton(BTN_CALC)
    btn_calc.icon_custom_emoji_id = "5375296873982604963"  # деньги слева
    btn_calc.style = "success"  # зелёная
    
    kb.row(btn_rate, btn_help)
    kb.row(btn_calc)
    return kb


def kb_type_selection():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    
    btn_shoes = types.KeyboardButton(BTN_SHOES)
    btn_shoes.icon_custom_emoji_id = "5372917273122054051"  # кастом-эмодзи для обуви
    btn_shoes.style = "primary"  # синяя
    
    btn_cloth = types.KeyboardButton(BTN_CLOTH)
    btn_cloth.icon_custom_emoji_id = "5375106250449100282"  # кастом-эмодзи для одежды
    btn_cloth.style = "primary"  # синяя
    
    btn_other = types.KeyboardButton(BTN_OTHER)
    btn_other.icon_custom_emoji_id = "5380056101473492248"  # кастом-эмодзи для прочего
    btn_other.style = "primary"  # синяя
    
    kb.row(btn_shoes, btn_cloth)
    kb.row(btn_other)
    
    btn_help = types.KeyboardButton(BTN_HELP)
    btn_help.icon_custom_emoji_id = "5465169893580086142"  # кастом-эмодзи для помощи
    
    btn_back = types.KeyboardButton(BTN_BACK)
    btn_back.icon_custom_emoji_id = "5264727218734524899"  # кастом-эмодзи для назад
    
    kb.row(btn_help, btn_back)
    return kb


def kb_back_help():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    
    btn_help = types.KeyboardButton(BTN_HELP)
    btn_help.icon_custom_emoji_id = "5465169893580086142"  # кастом-эмодзи для помощи
    
    btn_back = types.KeyboardButton(BTN_BACK)
    btn_back.icon_custom_emoji_id = "5264727218734524899"  # кастом-эмодзи для назад
    
    kb.row(btn_help, btn_back)
    return kb


def kb_after_total():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    
    btn_calc = types.KeyboardButton(BTN_CALC)
    btn_calc.icon_custom_emoji_id = "5375296873982604963"  # деньги слева
    btn_calc.style = "primary"  # синяя
    
    btn_order = types.KeyboardButton(BTN_ORDER)
    btn_order.icon_custom_emoji_id = "5472164874886846699"  # кастом-эмодзи для заказать
    btn_order.style = "success"  # зелёная
    
    btn_help = types.KeyboardButton(BTN_HELP)
    btn_help.icon_custom_emoji_id = "5465169893580086142"  # кастом-эмодзи для помощи
    
    kb.add(btn_calc, btn_order, btn_help)
    return kb


def kb_promo():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    
    btn_skip = types.KeyboardButton(BTN_SKIP)
    btn_skip.icon_custom_emoji_id = "5471978009449731768"  # кастом-эмодзи для пропустить
    kb.row(btn_skip)
    
    btn_help = types.KeyboardButton(BTN_HELP)
    btn_help.icon_custom_emoji_id = "5465169893580086142"  # кастом-эмодзи для помощи
    
    btn_back = types.KeyboardButton(BTN_BACK)
    btn_back.icon_custom_emoji_id = "5264727218734524899"  # кастом-эмодзи для назад
    
    kb.row(btn_help, btn_back)
    return kb


def kb_subscribe():
    from config import CHANNEL_USERNAME
    kb = types.InlineKeyboardMarkup(row_width=1)
    url = CHANNEL_USERNAME
    if url.startswith("@"):
        url = f"https://t.me/{url[1:]}"
    kb.add(types.InlineKeyboardButton("📢 Подписаться", url=url))
    kb.add(types.InlineKeyboardButton("✅ Проверить подписку", callback_data="sub:check"))
    return kb


def kb_admin_panel():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("📊 Промо-стат", callback_data="adm:promo_stats"),
        types.InlineKeyboardButton("👥 Клиенты", callback_data="adm:clients"),
    )
    kb.add(
        types.InlineKeyboardButton("🏆 Топ клиент", callback_data="adm:top_client"),
        types.InlineKeyboardButton("📣 Рассылка", callback_data="adm:broadcast"),
    )
    kb.add(
        types.InlineKeyboardButton("➕ Наценка", callback_data="adm:markup"),
        types.InlineKeyboardButton("🔄 Обновить", callback_data="adm:refresh"),
    )
    return kb


def kb_clients_export():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("📄 Excel (CSV)", callback_data="adm:clients_csv"),
        types.InlineKeyboardButton("🗂 JSON", callback_data="adm:clients_json"),
    )
    return kb