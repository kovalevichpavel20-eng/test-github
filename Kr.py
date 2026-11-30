import random
import re
import shutil
import time
from curl_cffi import requests

GB_PATTERN = re.compile(r'(\d+)\s*(?:ГБ|GB)', re.IGNORECASE)

# Запрещённые слова для обычных ПК (ноутбучная и серверная память)
FORBIDDEN_WORDS = ("so-dimm", "sodimm", "registered", "rdimm", "lrdimm", "ecc")

def create_session(base_page):
    """Создаёт браузерную сессию и получает свежие cookies."""
    session = requests.Session(impersonate="chrome")
    session.headers.update({
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": base_page,
        "X-Requested-With": "XMLHttpRequest",
    })
    try:
        session.get(base_page, timeout=15)
        time.sleep(random.uniform(0.8, 1.5))
    except Exception:
        pass
    return session

def get_best_ddr4_dimm_ram():
    W = shutil.get_terminal_size(fallback=(80, 24)).columns
    sep = "=" * min(68, W)

    print(sep)
    print("🔍 ПОИСК ВЫГОДНОЙ ПАМЯТИ DDR4 DIMM ДЛЯ ПК (ONLINER.BY)")
    print(sep)

    base_page = "https://catalog.onliner.by/dram"
    api_url = "https://catalog.onliner.by/sdapi/catalog.api/search/dram"

    session = create_session(base_page)

    ram_list = []
    page = 1
    pages_done = 0
    total_seen = 0
    t_start = time.perf_counter()

    # Сортировка от дешёвых к дорогим: все выгодные DDR4 DIMM находятся в первых 55 страницах
    max_pages_to_scan = 55

    while page <= max_pages_to_scan:
        params = {
            "order": "price:asc",
            "page": page,
        }
        data = None

        for attempt in range(1, 5):
            try:
                response = session.get(api_url, params=params, timeout=15)
                if response.status_code == 200 and response.text:
                    data = response.json()
                    break
                elif response.status_code in (403, 429):
                    print(f"\n⚠️ Временный лимит запросов (HTTP {response.status_code}) на стр. {page}.")
            except Exception:
                pass

            wait_sec = attempt * 12
            print(f"\n⏸️ Пауза {wait_sec} сек. и обновление сессии (попытка {attempt}/4)...")
            time.sleep(wait_sec)
            session = create_session(base_page)

        if not data:
            print(f"\n❌ Остановка на стр. {page}: сервер временно ограничил доступ.")
            break

        products = data.get("products")
        if not products:
            break

        pages_done += 1
        last_page = min(data.get("page", {}).get("last", 1), max_pages_to_scan)
        print(f"\r⚡ Страница {page}/{last_page} | Просмотрено: {total_seen} | DDR4 DIMM: {len(ram_list)}", end="", flush=True)

        for item in products:
            total_seen += 1

            prices = item.get("prices")
            if not prices or not prices.get("price_min"):
                continue

            desc_lower = item.get("description", "").lower()
            name_lower = item.get("full_name", "").lower()
            full_text = f"{name_lower} {desc_lower}"

            # Строго обычная DDR4 DIMM для ПК: исключаем SO-DIMM, Registered, ECC, RDIMM, LRDIMM
            if "ddr4 dimm" not in desc_lower:
                continue
            if any(word in full_text for word in FORBIDDEN_WORDS):
                continue

            desc_list = item.get("description_list")
            if not desc_list:
                continue

            match = GB_PATTERN.search(next(iter(desc_list)))
            if not match:
                continue

            capacity = int(match.group(1))
            if capacity > 0:
                price = float(prices["price_min"]["amount"])
                ram_list.append({
                    "name": item.get("full_name", ""),
                    "capacity": capacity,
                    "price": price,
                    "price_per_gb": price / capacity,
                    "link": item.get("html_url", ""),
                })

        if page >= last_page:
            break

        page += 1
        time.sleep(random.uniform(0.6, 1.1))

    elapsed = time.perf_counter() - t_start
    print(f"\r✅ Сканирование завершено!{' ' * 45}")

    if not ram_list:
        print("Товары не найдены.")
        return

    ram_list.sort(key=lambda x: x["price_per_gb"])
    best = next(iter(ram_list))

    print(sep)
    print("🏆 САМАЯ ВЫГОДНАЯ ПАМЯТЬ DDR4 DIMM ДЛЯ ПК НА ONLINER.BY")
    print(sep)
    print(f"Модель   : {best['name']}")
    print(f"Объем    : {best['capacity']} ГБ")
    print(f"Цена     : {best['price']:.2f} BYN")
    print(f"Выгода   : {best['price_per_gb']:.2f} BYN за 1 ГБ")
    print(f"Ссылка   : {best['link']}")
    print(sep)

    print("\nТОП-5 ПРЕДЛОЖЕНИЙ ПО ЦЕНЕ ЗА 1 ГБ:")
    print(f"{'№':<2} | {'BYN/ГБ':<7} | {'Цена':<9} | {'Объем':<6} | {'Модель'}")
    print("-" * min(68, W))

    for idx, item in enumerate(ram_list[:5], start=1):
        cap_str = f"{item['capacity']} ГБ"
        prefix = f"{idx:<2} | {item['price_per_gb']:<7.2f} | {item['price']:<9.2f} | {cap_str:<6} | "
        name = item["name"]
        max_name = W - len(prefix) - 1
        if len(name) > max_name:
            name = name[:max(0, max_name - 3)] + "..."
        print(prefix + name)

    analyzed = len(ram_list)
    avg_page_ms = (elapsed / pages_done * 1000) if pages_done > 0 else 0
    avg_item_ms = (elapsed / total_seen * 1000) if total_seen > 0 else 0

    print("\n" + sep)
    print("📊 СТАТИСТИКА ПОИСКА")
    print(sep)
    print(f"Страниц обработано         : {pages_done}")
    print(f"Товаров просмотрено        : {total_seen}")
    print(f"Подходит DDR4 DIMM (ПК)    : {analyzed}")
    print(f"Общее время поиска         : {elapsed:.2f} сек")
    print(f"Среднее время на страницу  : {avg_page_ms:.0f} мс")
    print(f"Среднее время на 1 товар   : {avg_item_ms:.2f} мс")
    print(sep)


if __name__ == "__main__":
    get_best_ddr4_dimm_ram()
