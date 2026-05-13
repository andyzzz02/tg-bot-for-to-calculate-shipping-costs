import json
import os
import time
import threading
import requests
import xml.etree.ElementTree as ET
from decimal import Decimal, ROUND_UP
from threading import RLock
from typing import Optional  # ← ДОБАВИТЬ для Python 3.9

from config import CBR_DAILY_XML, RATE_TTL_SECONDS, RATE_FILE, RATE_MARKUP_FILE
from utils import log_event

_RATE_LOCK = RLock()
RATE_CACHE: Optional[Decimal] = None  # ← ИСПРАВЛЕНО
RATE_MARKUP_RUB = Decimal(os.getenv("RATE_MARKUP_RUB", "1"))
_rate_last_fetch_ts = 0.0


def _atomic_save(path: str, data: dict) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def save_rate(new_rate: Decimal) -> None:
    with _RATE_LOCK:
        _atomic_save(RATE_FILE, {"rate": str(new_rate)})


def load_rate() -> None:
    global RATE_CACHE, _rate_last_fetch_ts
    try:
        with open(RATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        val = str(data.get("rate", "")).strip()
        if val:
            RATE_CACHE = Decimal(val)
            _rate_last_fetch_ts = time.time()
    except FileNotFoundError:
        RATE_CACHE = None
    except Exception as e:
        print(f"Не удалось загрузить курс: {e}")


def save_rate_markup(val: Decimal) -> None:
    try:
        _atomic_save(RATE_MARKUP_FILE, {"markup": str(val)})
    except Exception as e:
        print(f"Не удалось сохранить наценку: {e}")


def load_rate_markup() -> None:
    global RATE_MARKUP_RUB
    try:
        with open(RATE_MARKUP_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        raw = str(data.get("markup", "")).strip()
        if raw:
            RATE_MARKUP_RUB = Decimal(raw)
    except FileNotFoundError:
        return
    except Exception as e:
        print(f"Не удалось загрузить наценку: {e}")


def _fetch_cny_rate_from_cbr() -> Decimal:
    """Получает курс CNY с ЦБ РФ и округляет в большую сторону до десятых"""
    r = requests.get(CBR_DAILY_XML, timeout=(3, 3), headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    root = ET.fromstring(r.content)
    for v in root.findall("Valute"):
        code = (v.findtext("CharCode") or "").strip()
        if code == "CNY":
            nominal = Decimal((v.findtext("Nominal") or "1").strip())
            value_raw = (v.findtext("Value") or "").strip().replace(",", ".")
            value = Decimal(value_raw)
            # Округляем курс в большую сторону до десятых
            return (value / nominal).quantize(Decimal('0.1'), rounding=ROUND_UP)
    raise RuntimeError("CNY не найден в ответе ЦБ")


def get_rate() -> Decimal:
    """
    Возвращает курс юаня = курс ЦБ РФ + 1 рубль.
    Например: курс ЦБ 11.5 → возвращает 12.5
    """
    global RATE_CACHE, _rate_last_fetch_ts

    # Если кэш свежий — используем его
    if RATE_CACHE is not None and (time.time() - _rate_last_fetch_ts) < RATE_TTL_SECONDS:
        return RATE_CACHE + RATE_MARKUP_RUB

    # Пробуем получить свежий курс с ЦБ
    try:
        fresh = _fetch_cny_rate_from_cbr()
        RATE_CACHE = fresh
        _rate_last_fetch_ts = time.time()
        save_rate(fresh)
        return fresh + RATE_MARKUP_RUB
    except Exception as e:
        log_event("RATE", f"Ошибка получения курса ЦБ: {e}")
        # Если есть кэш — используем его
        if RATE_CACHE is not None:
            return RATE_CACHE + RATE_MARKUP_RUB
        # Если ничего нет — возвращаем fallback курс 12 рублей
        log_event("RATE", "Используем fallback курс 12₽")
        return Decimal("12")


def start_background_updater():
    """Фоновое обновление курса каждые RATE_TTL_SECONDS"""
    def updater():
        while True:
            time.sleep(RATE_TTL_SECONDS)
            try:
                fresh = _fetch_cny_rate_from_cbr()
                with _RATE_LOCK:
                    global RATE_CACHE, _rate_last_fetch_ts
                    RATE_CACHE = fresh
                    _rate_last_fetch_ts = time.time()
                    save_rate(fresh)
                log_event("RATE", f"Фоновое обновление: {fresh}")
            except Exception as e:
                log_event("RATE", f"Ошибка фонового обновления: {e}")
    thread = threading.Thread(target=updater, daemon=True)
    thread.start()