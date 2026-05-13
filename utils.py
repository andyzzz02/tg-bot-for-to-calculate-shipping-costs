import logging
import os
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, ROUND_UP
from functools import wraps

from config import BOT_QUIET, DEBUG_LOG

# Настройка логов
logging.basicConfig(level=logging.ERROR)
logging.getLogger("urllib3").setLevel(logging.ERROR)
logging.getLogger("requests").setLevel(logging.ERROR)

# Цветной вывод
try:
    from colorama import init as _colorama_init, Fore, Style
    _colorama_init(autoreset=True)
    _GREEN, _CYAN, _YELLOW, _MAGENTA, _BOLD, _RESET = (
        Fore.GREEN, Fore.CYAN, Fore.YELLOW, Fore.MAGENTA, Style.BRIGHT, Style.RESET_ALL
    )
except ImportError:
    _GREEN, _CYAN, _YELLOW, _MAGENTA, _BOLD, _RESET = (
        "\033[92m", "\033[96m", "\033[93m", "\033[95m", "\033[1m", "\033[0m"
    )


def now():
    return datetime.now().strftime("%H:%M")


def log_event(tag: str, msg: str, color: str = ""):
    if BOT_QUIET:
        return
    print(f"{_BOLD}{color or ''}{now()} [{tag}]{_RESET} {msg}")


def fmt_rate(r: Decimal) -> str:
    try:
     
        return f"{Decimal(r).quantize(Decimal('0.1'), rounding=ROUND_UP)}"
    except Exception:
        return str(r)


def rate_display(rate: Decimal) -> Decimal:
   
    return Decimal(rate).quantize(Decimal('0.1'), rounding=ROUND_UP)


def calc_yuan_from_total(total_rub: int, rate: Decimal) -> int:
    r = rate_display(rate)
    if r <= 0:
        return 0

    return int((Decimal(total_rub) / r).quantize(Decimal('1'), rounding=ROUND_UP))


def _name(user):
    nm = (user.username or user.first_name or str(user.id))
    if user.username:
        nm = '@' + user.username
    return f"{_BOLD}{_CYAN}{nm}{_RESET}"


def who(message):
    return f"{_name(message.from_user)}"


def safe(bot, db):
    """Декоратор для проверки подписки и обработки ошибок"""
    def decorator(fn):
        @wraps(fn)
        def wrapper(message, *args, **kwargs):
            from handlers.common import require_subscribe
            try:
                if not require_subscribe(bot, db, message):
                    return None
            except Exception:
                return None

            try:
                return fn(message, *args, **kwargs)
            except Exception as e:
                if not BOT_QUIET:
                    print(f"{_BOLD}{_YELLOW}{now()} [ОШИБКА]{_RESET} {who(message)} {e}")
                try:
                    bot.send_message(message.chat.id, "⚠️ Произошла непредвиденная ошибка. Попробуйте ещё раз.")
                except Exception:
                    pass
                return None
        return wrapper
    return decorator