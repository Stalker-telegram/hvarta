#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Экспорт всех заданий ЕГЭ по русскому языку с reshai.online в JSON.

Структура сайта (проверена на реальном HTML, см. debug_page.html):
  - Главная предмета: /ege/subjects/russian_language
      содержит 14 ссылок вида /ege/subjects/russian_language/tasks/russian_language.{slug}
      (сумма задач по темам = 2073).
  - Категория: пагинация <a rel="next"> в nav.pager, по 20 заданий на страницу,
      ссылки на задания: /ege/subjects/russian_language/tasks/{6-hex-ID}.
  - Страница задания:
      .task-num                 -> номер задания
      .task-title .sub          -> "ЕГЭ · Русский язык · Задание N · Тема"
      .chip (Базовая/...)       -> сложность
      .chip-ghost .mono         -> ФИПИ ID
      details.material          -> "Статья к заданию": summary b (заголовок) + .m-body (текст)
      .statement                -> формулировка задания
      details.origin .o-body    -> "Исходное условие" (оригинал ФИПИ / разбор)
      .task-a-opts label.opt    -> варианты ответа: .marker (номер) + .opt-t (текст)
  - Ответ НЕ на странице задания, а на /answer: .answer-final .big
"""

from __future__ import annotations

import json
import os
import random
import re
import sys
import time
from urllib.parse import urlparse, urlunparse

from playwright.sync_api import sync_playwright

BASE = "https://reshai.online"
MAIN_URL = f"{BASE}/ege/subjects/russian_language"
OUTPUT_FILE = "/home/cageyserg/Документы/ege_tasks.json"

# Невидимые watermark-символы, которые сайт вставляет в текст
INVISIBLE_RE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\u00ad]")
# Ссылка на задание: путь заканчивается на 6 hex-символов
TASK_PATH_RE = re.compile(r"^/ege/subjects/russian_language/tasks/[A-Fa-f0-9]{6}$")
# Ссылка на категорию (тему): russian_language.{slug}
CAT_PATH_RE = re.compile(r"^/ege/subjects/russian_language/tasks/russian_language\.[a-z-]+$")


# ---------------------------------------------------------------- утилиты

def clean_text(s: str | None) -> str | None:
    """Убирает watermark-символы, лишние пробелы и пустые строки."""
    if not s:
        return None
    s = INVISIBLE_RE.sub("", s)
    s = re.sub(r"[ \t]+", " ", s)
    lines = [ln.strip() for ln in s.splitlines()]
    s = "\n".join(ln for ln in lines if ln)
    return s.strip() or None


def norm_url(href: str) -> str:
    """Абсолютный URL без query-параметров и фрагмента (для дедупликации)."""
    full = href if href.startswith("http") else BASE + href
    p = urlparse(full)
    return urlunparse((p.scheme, p.netloc, p.path, "", "", ""))


def sleep_human(lo: float = 1.0, hi: float = 2.0) -> None:
    time.sleep(random.uniform(lo, hi))


def load_existing() -> tuple[list[dict], set[str]]:
    """Resume: читает уже сохранённые задания."""
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            urls = {d.get("url") for d in data if isinstance(d, dict) and d.get("url")}
            print(f"📂 Найдено сохранённых заданий: {len(data)} (уникальных URL: {len(urls)})")
            return data, urls
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return [], set()


def save(results: list[dict]) -> None:
    tmp = OUTPUT_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    os.replace(tmp, OUTPUT_FILE)


# ---------------------------------------------------------------- JS-извлечение (только raw-строки!)

EXTRACT_JS = r"""() => {
    // Раскрываем все <details>, чтобы innerText содержал полный текст
    document.querySelectorAll('details').forEach(d => { d.open = true; });

    const clean = (s) => s == null ? null : String(s)
        .replace(/[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\u00ad]/g, '')
        .replace(/[ \t]+/g, ' ')
        .split('\n').map(l => l.trim()).filter(l => l).join('\n').trim() || null;

    const res = {};

    // ФИПИ ID: чип "ФИПИ D19D8F"
    let fipi = null;
    for (const chip of document.querySelectorAll('.chip')) {
        const t = (chip.textContent || '').replace(/[\u200b-\u200f\ufeff]/g, '');
        if (/ФИПИ/.test(t)) {
            const m = t.match(/([A-Fa-f0-9]{6})/);
            if (m) { fipi = m[1].toUpperCase(); break; }
        }
    }
    res.fipi_id = fipi;

    // Номер задания
    const numEl = document.querySelector('.task-num');
    res.task_number = numEl ? parseInt(numEl.textContent.trim(), 10) : null;

    // Сложность: чип с текстом Базовая/Повышенная/Высокая
    res.difficulty = null;
    for (const chip of document.querySelectorAll('.chip')) {
        const t = (chip.textContent || '').trim();
        if (/^(Базовая|Повышенная|Высокая)/.test(t)) { res.difficulty = t; break; }
    }

    // Тема: последний сегмент подзаголовка "ЕГЭ · Русский язык · Задание N · Тема"
    const sub = document.querySelector('.task-title .sub');
    res.topic = null;
    if (sub) {
        const parts = (sub.innerText || '').split('·').map(s => s.trim()).filter(s => s);
        if (parts.length >= 2) res.topic = parts[parts.length - 1];
    }

    // Статья к заданию (общий текст)
    const mat = document.querySelector('details.material');
    res.article_title = null;
    res.common_text = null;
    if (mat) {
        const titleEl = mat.querySelector('summary b');
        res.article_title = clean(titleEl ? titleEl.textContent : null);
        const bodyEl = mat.querySelector('.m-body');
        res.common_text = clean(bodyEl ? bodyEl.innerText : null);
    }

    // Формулировка задания
    const st = document.querySelector('.statement');
    res.task_text = clean(st ? st.innerText : null);

    // Варианты ответа
    res.options = [];
    for (const lab of document.querySelectorAll('.task-a-opts label.opt')) {
        const marker = lab.querySelector('.marker');
        const optT = lab.querySelector('.opt-t');
        const num = marker ? parseInt(marker.textContent.trim(), 10) : null;
        const text = clean(optT ? optT.innerText : null);
        if (num != null || text) res.options.push({ num: num, text: text });
    }

    // Исходное условие (оригинал из банка ФИПИ) — он же разбор условия
    const origin = document.querySelector('details.origin .o-body');
    res.explanation = clean(origin ? origin.innerText : null);

    return res;
}"""

ANSWER_JS = r"""() => {
    const clean = (s) => s == null ? null : String(s)
        .replace(/[\u200b-\u200f\ufeff]/g, '').trim() || null;
    const big = document.querySelector('.answer-final .big');
    if (big) return clean(big.textContent);
    const cells = Array.from(document.querySelectorAll('.answer-final .cells .cell'))
        .map(c => clean(c.textContent)).filter(Boolean);
    return cells.length ? cells.join('') : null;
}"""


# ---------------------------------------------------------------- сбор ссылок

def get_categories(page) -> list[str]:
    """14 категорий (тем) с главной страницы предмета."""
    print("🔍 Сбор категорий с главной страницы...")
    page.goto(MAIN_URL, wait_until="domcontentloaded", timeout=60000)
    sleep_human(1.5, 2.5)
    hrefs = page.evaluate(
        r"""() => Array.from(document.querySelectorAll('a[href]')).map(a => a.getAttribute('href'))"""
    )
    cats = set()
    for h in hrefs or []:
        if not h:
            continue
        p = urlparse(h if h.startswith("http") else BASE + h)
        if CAT_PATH_RE.match(p.path):
            cats.add(norm_url(h))
    cats = sorted(cats)
    print(f"✅ Найдено категорий: {len(cats)}")
    for c in cats:
        print(f"   - {c}")
    return cats


def collect_task_links(page, category_url: str) -> list[str]:
    """Собирает все ссылки на задания внутри категории с пагинацией."""
    links: set[str] = set()
    url = category_url
    stall = 0
    for page_no in range(1, 300):  # защита от бесконечного цикла
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            print(f"   ⚠️ Страница {page_no} не загрузилась: {e}")
            break
        sleep_human(0.8, 1.5)

        hrefs = page.evaluate(
            r"""() => Array.from(document.querySelectorAll('a[href]')).map(a => a.getAttribute('href'))"""
        )
        new_on_page = 0
        for h in hrefs or []:
            if not h:
                continue
            p = urlparse(h if h.startswith("http") else BASE + h)
            if TASK_PATH_RE.match(p.path):
                full = norm_url(h)
                if full not in links:
                    links.add(full)
                    new_on_page += 1

        # Пагинация: <a rel="next"> в nav.pager
        next_href = page.evaluate(
            r"""() => { const a = document.querySelector('nav.pager a[rel="next"]'); return a ? a.getAttribute('href') : null; }"""
        )
        print(f"   стр. {page_no}: +{new_on_page} ссылок (всего {len(links)})"
              + ("" if next_href else " — последняя"))
        if not next_href:
            break
        # ВАЖНО: query-параметр пагинации (?page=N) сохраняем — нормализация
        # только для дедупликации ссылок на задания, не для перехода по пагинации
        next_url = next_href if next_href.startswith("http") else BASE + next_href
        if next_url == url:  # next ведёт на ту же страницу — конец
            print("   ⛔ next == текущий URL, остановка пагинации")
            break
        if new_on_page == 0:
            stall += 1
            if stall >= 2:  # две страницы подряд без новых ссылок — конец
                print("   ⛔ 2 страницы подряд без новых ссылок, остановка пагинации")
                break
        else:
            stall = 0
        url = next_url
        sleep_human(0.5, 1.0)
    return sorted(links)


# ---------------------------------------------------------------- обработка задания

def process_task(page, task_url: str) -> dict | None:
    """Открывает страницу задания + страницу ответа, извлекает все поля."""
    page.goto(task_url, wait_until="domcontentloaded", timeout=60000)
    sleep_human(1.0, 2.0)

    data = page.evaluate(EXTRACT_JS)
    if not data:
        return None

    # Fallback ID из URL
    if not data.get("fipi_id"):
        m = re.search(r"/tasks/([A-Fa-f0-9]{6})$", task_url)
        if m:
            data["fipi_id"] = m.group(1).upper()

    # Ответ — на отдельной странице /answer
    answer = None
    try:
        page.goto(task_url + "/answer", wait_until="domcontentloaded", timeout=60000)
        sleep_human(0.8, 1.5)
        answer = page.evaluate(ANSWER_JS)
    except Exception as e:
        print(f"      ⚠️ Не удалось получить ответ: {e}")

    return {
        "url": task_url,
        "fipi_id": data.get("fipi_id"),
        "task_number": data.get("task_number"),
        "difficulty": data.get("difficulty"),
        "topic": data.get("topic"),
        "article_title": data.get("article_title"),
        "common_text": data.get("common_text"),
        "task_text": data.get("task_text"),
        "options": data.get("options") or [],
        "answer": answer,
        "explanation": data.get("explanation"),
        "source": "reshai.online",
    }


# ---------------------------------------------------------------- main

def main() -> None:
    test_mode = "--test" in sys.argv  # только 1 категория, первые 5 заданий
    results, existing_urls = load_existing()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="ru-RU",
            viewport={"width": 1600, "height": 1000},
        )
        page = context.new_page()

        categories = get_categories(page)
        if test_mode:
            categories = categories[:1]
            print("🧪 ТЕСТОВЫЙ РЕЖИМ: одна категория, не более 5 заданий")

        total_new = 0
        total_failed = 0
        unsaved_since = 0

        try:
            for ci, cat in enumerate(categories, 1):
                print(f"\n{'=' * 70}\n📁 Категория [{ci}/{len(categories)}]: {cat}")
                try:
                    task_links = collect_task_links(page, cat)
                except Exception as e:
                    print(f"  ❌ Ошибка сбора ссылок категории: {e}")
                    continue
                print(f"  🔎 Заданий в категории: {len(task_links)}")

                done_in_cat = 0
                for ti, turl in enumerate(task_links, 1):
                    if turl in existing_urls:
                        done_in_cat += 1
                        continue
                    if test_mode and total_new >= 5:
                        break

                    print(f"  [{ti}/{len(task_links)}] {turl}")
                    record = None
                    for attempt in (1, 2):  # один повтор при ошибке
                        try:
                            record = process_task(page, turl)
                            break
                        except Exception as e:
                            print(f"    ❌ Попытка {attempt} не удалась: {e}")
                            sleep_human(2.0, 3.0)

                    if record is None or not record.get("task_text"):
                        # диагностика: что реально на странице
                        try:
                            print(f"    🔎 Диагностика: url={page.url} title={page.title()!r}")
                        except Exception:
                            pass
                    if record and record.get("task_text"):
                        results.append(record)
                        existing_urls.add(turl)
                        total_new += 1
                        unsaved_since += 1
                        if unsaved_since >= 10:
                            save(results)
                            unsaved_since = 0
                        print(
                            f"    💾 №{record['task_number']} | ФИПИ {record['fipi_id']} "
                            f"| {record['difficulty']} | ответ: {record['answer']} "
                            f"| вариантов: {len(record['options'])} "
                            f"| статья: {'да' if record['common_text'] else 'нет'} "
                            f"| разбор: {'да' if record['explanation'] else 'нет'}"
                        )
                    else:
                        total_failed += 1
                        print("    ⚠️ Пропущено: не удалось извлечь данные")
                    done_in_cat += 1
                    sleep_human(1.0, 2.0)

                print(f"  📊 Категория завершена: обработано {done_in_cat}/{len(task_links)}")
                if test_mode:
                    break
        except KeyboardInterrupt:
            print("\n🛑 Прервано пользователем — сохраняю прогресс...")
        finally:
            save(results)
            browser.close()

    print(f"\n🎉 Готово! Новых заданий: {total_new}, пропущено: {total_failed}")
    print(f"📁 Всего в файле: {len(results)} → {OUTPUT_FILE}")


if __name__ == "__main__":
    main()