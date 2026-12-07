# -*- coding: utf-8 -*-
"""
Бот для заданий на ударение — версия для ТЕЛЕФОНА (Android + Termux), v3.0.

Перенос настольной версии 2.4. Вместо «глаз и мышки» (pyautogui + OCR) скрипт
работает как ещё одно приложение Telegram (библиотека Telethon):
  * получает сообщение бота с заданием и читает кнопки как ТЕКСТ
    (ударная буква — заглавная), без OCR и анализа пикселей;
  * нажимает кнопки напрямую — никаких координат экрана;
  * неверный ответ определяет по всплывающему ответу бота («Неверно…»).

Без изменений в логике перенесены: база слов, оценка вариантов, Pacer
(адаптивный темп), память неверных ответов, защита от зависания.
Новое: память сохраняется в файл и «учится» между запусками.

Запуск:
    python stress_bot_phone.py           спросит режим
    python stress_bot_phone.py --dry     пробный: ничего не нажимает
    python stress_bot_phone.py --live    рабочий
    python stress_bot_phone.py --reset   забыть api_id / api_hash / выбранного бота
"""

import asyncio
import getpass
import json
import os
import re
import sys
import time

from telethon import TelegramClient, events, errors

# ---------- параметры скорости (как в версии 2.4) ----------
TARGET_WPS = 2.0            # реалистичный максимум, слов в секунду
START_INTERVAL = 0.5        # быстрый старт (не меньше 0.4!)
MAX_INTERVAL = 3.0          # разумный предел замедления
SPEEDUP = 0.82              # ускорение после верного ответа
SLOWDOWN = 1.25             # замедление после неверного

# ---------- тайминги ----------
RESULT_TIMEOUT = 1.2        # сколько ждём смену задания после нажатия
WAIT_NEXT_TASK = 1.7        # если бот не ответил явно — ждём ещё столько
CLICK_TIMEOUT = 8.0         # сколько ждём ответ бота на нажатие кнопки
WRONG_ANSWER_DELAY = 1.0    # пауза после неверного ответа (было 2.5 из-за экрана ПК)
IDLE_RESYNC = 3.0           # если тихо дольше — перечитать последнее сообщение бота
RETRY_AFTER = 6.0           # задание висит без изменений — осторожно пробуем ещё раз

# ---------- признаки ----------
QUESTION_WORDS = ("выбер", "ударени", "задание")
# кнопки, которые точно не являются вариантами ответа
NOT_ANSWER = ("меню", "назад", "стоп", "пропуст", "выход", "выйти", "режим",
              "статист", "рейтинг", "помощь", "настрой", "правила", "заверш")

# ---------- защита от зависания ----------
STUCK_LIMIT = 10
MAX_TASKS = 1000000

# ---------- отладка ----------
DEBUG = True
VERBOSE = False             # в пробном режиме включается: показывает и пропущенные сообщения

# ---------- файлы (лежат рядом со скриптом) ----------
HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(HERE, "stress_bot_config.json")
MEMORY_FILE = os.path.join(HERE, "stress_bot_memory.json")
SESSION_FILE = os.path.join(HERE, "stress_bot")      # Telethon допишет .session

# ============================================================
# БАЗА ЗНАНИЙ (перенесена без изменений)
# ============================================================
KNOWLEDGE_RAW = """
аэропОрты, бАнты, бОроду, бухгАлтеров, вероисповЕдание, водопровОд, газопровОд,
граждАнство, дефИс, дешевИзна, диспансЕр, договорЁнность, докумЕнт, досУг, еретИк,
жалюзИ, знАчимость, Иксы, каталОг, квартАл, киломЕтр, кОнусов, корЫсть, крАны,
кремЕнь, кремнЯ, лЕкторов, лОктя, локтЕй, лыжнЯ, мЕстностей, намЕрение, нЕдруг,
недУг, некролОг, нЕнависть, нефтепровОд, новостЕй, нОгтя, ногтЕй, Отзыв, отзЫв,
Отрочество, партЕр, портфЕль, придАное, призЫв, свЁкла, сирОты, созЫв, сосредотОчение,
срЕдства, стАтуя, столЯр, тамОжня, тОрты, тУфля, цемЕнт, цЕнтнер, цепОчка, шАрфы,
шофЁр, экспЕрт, вернА, знАчимый, красИвее, красИвейший, кУхонный, ловкА, мозаИчный,
оптОвый, прозорлИвый, прозорлИва, слИвовый, бралА, бралАсь, взялА, взялАсь, влилАсь,
ворвалАсь, воспринЯть, воспринялА, воссоздалА, вручИт, гналА, гналАсь, добралА,
добралАсь, дождалАсь, дозвонИтся, дозИровать, ждалА, закУпорить, занЯть, зАнял,
занялА, зАняли, заперлА, запломбировАть, защемИт, звалА, звонИт, кАшлянуть, клАла,
клЕить, крАлась, кровоточИть, лгалА, лилА, лилАсь, наделИт, надорвалАсь, назвалАсь,
накренИтся, налилА, нарвалА, начАть, нАчал, началА, нАчали, обзвонИт, облегчИть,
облегчИт, облилАсь, обнялАсь, обогналА, ободралА, ободрИть, ободрИт, ободрИться,
ободрИтся, обострИть, одолжИть, одолжИт, озлОбить, оклЕить, окружИт, опОшлить,
освЕдомиться, освЕдомится, отбылА, отдалА, откУпорить, отозвалА, отозвалАсь,
перезвонИт, перелилА, плодоносИть, пломбировАть, повторИт, позвалА, позвонИт,
полилА, положИть, положИл, понЯть, понялА, послАла, прибЫть, прИбыл, прибылА,
прИбыли, принЯть, прИнял, принялА, прИняли, рвалА, сверлИт, снялА, создалА,
сорвалА, убралА, углубИть, укрепИт, чЕрпать, щемИт, щЁлкать, довезЁнный, зАгнутый,
зАнятый, занятА, зАпертый, заселЁнный, заселенА, кровоточАщий, нажИвший, налИвший,
нанЯвшийся, начАвший, нАчатый, низведЁнный, облегчЁнный, ободрЁнный, обострЁнный,
отключЁнный, повторЁнный, поделЁнный, понЯвший, прИнятый, принятА, приручЁнный,
прожИвший, снятА, сОгнутый, углублЁнный, закУпорив, начАв, начАвшись, отдАв, понЯв,
прибЫв, создАв, вОвремя, дОверху, дОнизу, дОсуха, зАсветло, надОлго, ненадОлго
"""

# ------------------------- Работа со словами -------------------------
ACUTE = "\u0301"            # значок ударения  ́


def norm(s):
    s = s.replace(ACUTE, "").lower().replace("ё", "е")
    return " ".join("".join(c if "а" <= c <= "я" or c == " " else " " for c in s).split())


def is_cyr(ch):
    return "а" <= ch <= "я" or "А" <= ch <= "Я" or ch in "ёЁ"


def stress_positions(s):
    """Номера ударных гласных в слове. Ударение = заглавная буква, буква ё
    или значок ударения после гласной."""
    acute, caps, idx = [], [], 0
    for ch in s:
        if ch == ACUTE:
            if idx > 0:
                acute.append(idx - 1)
        elif ch in "Ёё":
            caps.append(idx)
            idx += 1
        elif "а" <= ch <= "я":
            idx += 1
        elif "А" <= ch <= "Я":
            caps.append(idx)
            idx += 1
    if acute:                                   # ударение показано значком —
        return tuple(sorted(set(acute)))        # тогда заглавные буквы обычные
    return tuple(sorted(set(caps)))


BASE = {}
for w in KNOWLEDGE_RAW.replace("\n", " ").split(","):
    w = w.strip()
    if w:
        BASE.setdefault(norm(w), []).append((w, stress_positions(w)))

WRONG_MEMORY = set()        # {(слово, (позиции ударения,))} — точно неверные
RIGHT_MEMORY = {}           # {слово: {(позиции,), ...}} — точно верные


def load_memory():
    try:
        with open(MEMORY_FILE, encoding="utf-8") as f:
            data = json.load(f)
        for n, obs in data.get("wrong", []):
            WRONG_MEMORY.add((n, tuple(obs)))
        for n, lst in data.get("right", {}).items():
            RIGHT_MEMORY[n] = {tuple(o) for o in lst}
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"[!] Память не загрузилась ({e.__class__.__name__}) — начинаю с чистой")


def save_memory():
    data = {"wrong": [[n, list(o)] for n, o in sorted(WRONG_MEMORY)],
            "right": {n: [list(o) for o in sorted(v)] for n, v in RIGHT_MEMORY.items()}}
    try:
        tmp = MEMORY_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, MEMORY_FILE)
    except OSError:
        pass


def remember(text, right):
    n, obs = norm(text), stress_positions(text)
    if not n or not obs:
        return
    if right:
        RIGHT_MEMORY.setdefault(n, set()).add(obs)
    else:
        WRONG_MEMORY.add((n, obs))
    save_memory()


# ------------------------- Оценка вариантов -------------------------
_MARKER = re.compile(r"^\s*(?:\d{1,2}|[A-Za-zА-Яа-я])\s*[\)\.\:]\s+")


def clean_label(s):
    """Текст кнопки -> только кириллица (и значок ударения), без номеров и смайлов."""
    s = _MARKER.sub("", s or "")
    chars = [ch if (is_cyr(ch) or ch == ACUTE) else " " for ch in s]
    return " ".join("".join(chars).split())


def score_for(text):
    n = norm(text)
    obs = stress_positions(text)

    if obs in RIGHT_MEMORY.get(n, ()):          # уже угадывали именно так
        return 100
    if obs and (n, obs) in WRONG_MEMORY:        # уже ошибались именно так
        return 0
    if n not in BASE:
        return 0

    best = 0
    for original, base_stress in BASE[n]:
        if text.strip() == original:
            best = max(best, 100)
            continue
        if not obs:
            value = 60
        elif obs == base_stress:
            value = 100
        elif len(obs) == 1 and len(base_stress) == 1:
            value = 10
        else:
            value = 50
        best = max(best, value)
    return best


def rank_buttons(cands):
    ranked = []
    for c in cands:
        item = dict(c)
        item["score"] = score_for(c["text"])
        st = stress_positions(c["text"])
        item["stress"] = st[0] if st else -1
        item["bad"] = bool(st) and (norm(c["text"]), st) in WRONG_MEMORY
        ranked.append(item)
    # сначала по оценке; при равенстве непроверенные раньше «уже неверных»,
    # дальше — порядок как в чате (sort устойчивый)
    ranked.sort(key=lambda r: (-r["score"], r["bad"]))
    return ranked


def show_ranking(ranked):
    print("   [Ранжирование]:")
    for i, c in enumerate(ranked):
        mark = "   <- выберу" if i == 0 else ""
        print(f"      score={c['score']:3d}  {c['text']}{mark}")


# ------------------------- Разбор сообщения бота -------------------------
def is_question(text):
    n = norm(text)
    return any(w in n for w in QUESTION_WORDS) and "режим" not in n


def parse_task(msg):
    """Сообщение бота -> задание {mid, sig, key, question, cands} или None."""
    rows = getattr(msg, "buttons", None)
    if not rows:
        return None
    cands = []
    for row in rows:
        for b in row:
            if getattr(b, "data", None) is None:        # только inline-кнопки
                continue
            label = clean_label(getattr(b, "text", "") or "")
            n = norm(label)
            if not n or any(w in n for w in NOT_ANSWER):
                continue
            cands.append({"text": label, "button": b})
    if len(cands) < 2:
        return None

    lines = [ln.strip() for ln in (getattr(msg, "raw_text", "") or "").splitlines() if ln.strip()]
    question = next((ln for ln in lines if is_question(ln)), None)
    known = any(norm(c["text"]) in BASE or norm(c["text"]) in RIGHT_MEMORY for c in cands)
    if question is None and not known:          # похоже на меню, а не на задание
        return None

    sig = tuple(c["text"] for c in cands)       # порядок кнопок как в чате
    return {"mid": msg.id, "sig": sig, "key": (msg.id, sig),
            "question": question or (lines[0] if lines else "Задание"), "cands": cands}


def describe(msg):
    text = (getattr(msg, "raw_text", "") or "").replace("\n", " / ")[:80]
    rows = getattr(msg, "buttons", None) or []
    labels = [f"{getattr(b, 'text', '?')}" + ("" if getattr(b, "data", None) is not None else " (не inline)")
              for r in rows for b in r]
    return f"текст={text!r}; кнопки={labels}"


_WRONG_RE = re.compile(r"не\s?верн|не\s?правильн|ошибочн|ошибся|не угадал")
_RIGHT_RE = re.compile(r"\b(верно|правильно|молодец|отлично|угадал)\b")


def classify_answer(ans):
    """Всплывающий ответ бота -> 'wrong' | 'right' | None (ответа нет/неясно)."""
    text = getattr(ans, "message", None) if ans is not None else None
    n = norm(text or "")
    if not n:
        return None
    if _WRONG_RE.search(n):
        return "wrong"
    if _RIGHT_RE.search(n):
        return "right"
    return None


# ------------------------- Pacer (адаптивный темп) -------------------------
class Pacer:
    def __init__(self):
        self.min_interval = 1.0 / TARGET_WPS
        self.interval = START_INTERVAL
        self.last_click = -1e9
        self.right = 0
        self.wrong = 0
        self.started = time.monotonic()

    async def wait(self):
        dt = self.interval - (time.monotonic() - self.last_click)
        if dt > 0:
            await asyncio.sleep(dt)

    def mark_click(self):
        self.last_click = time.monotonic()

    def on_right(self):
        self.right += 1
        self.interval = max(self.min_interval, self.interval * SPEEDUP)

    def on_wrong(self):
        self.wrong += 1
        self.interval = min(MAX_INTERVAL, self.interval * SLOWDOWN)

    def on_stuck(self):
        self.interval = min(MAX_INTERVAL, self.interval * 1.3)

    def stats(self):
        el = max(time.monotonic() - self.started, 1e-6)
        return (f"темп {self.right / el:.2f} слов/с, интервал {self.interval:.2f} с "
                f"(цель {self.min_interval:.2f} с), верно {self.right}, неверно {self.wrong}")


# ------------------------- Текущее задание -------------------------
class Feed:
    """Хранит последнее задание бота и будит ожидающих, когда оно меняется."""

    def __init__(self):
        self.task = None
        self.version = 0
        self._ev = asyncio.Event()

    def _bump(self):
        self.version += 1
        self._ev.set()

    def update(self, msg):
        try:
            task = parse_task(msg)
        except Exception as e:
            if DEBUG:
                print(f"   [!] Не смог разобрать сообщение: {e.__class__.__name__}: {e}")
            return
        cur = self.task
        if task is None:
            if cur is not None and cur["mid"] == getattr(msg, "id", None):
                self.task = None                # у задания убрали кнопки
                self._bump()
            elif VERBOSE:
                print("   [пропуск] " + describe(msg))
            return
        if cur is not None and cur["key"] == task["key"]:
            self.task = task                    # то же задание, свежие объекты кнопок
            return
        self.task = task
        self._bump()

    async def wait_change(self, since, timeout):
        end = time.monotonic() + timeout
        while self.version == since:
            left = end - time.monotonic()
            if left <= 0:
                return False
            self._ev.clear()
            try:
                await asyncio.wait_for(self._ev.wait(), left)
            except asyncio.TimeoutError:
                return False
        return True


# ------------------------- Решение заданий -------------------------
class Solver:
    def __init__(self, client, entity, feed, pacer, live):
        self.client = client
        self.entity = entity
        self.feed = feed
        self.pacer = pacer
        self.live = live
        self.count = 0

    async def refresh(self):
        """Страховка: перечитать последние сообщения бота (вдруг событие потерялось)."""
        try:
            msgs = await self.client.get_messages(self.entity, limit=5)
        except Exception as e:
            print(f"   [!] Не удалось перечитать чат: {e.__class__.__name__}")
            return
        for m in reversed(list(msgs)):
            if not getattr(m, "out", False):
                self.feed.update(m)

    async def click(self, button):
        try:
            return await asyncio.wait_for(button.click(), CLICK_TIMEOUT)
        except asyncio.TimeoutError:
            return None
        except errors.FloodWaitError as e:
            print(f"   [!] Telegram просит подождать {e.seconds} с")
            await asyncio.sleep(e.seconds + 1)
            self.pacer.on_stuck()
            return None
        except errors.RPCError as e:
            print(f"   [!] Ошибка Telegram: {e.__class__.__name__}")
            return None
        except (OSError, ConnectionError):
            print("   [!] Проблема со связью, жду...")
            await asyncio.sleep(2)
            return None

    def _same(self, task):
        cur = self.feed.task
        return cur is not None and cur["key"] == task["key"]

    async def solve_task(self, task, retry=False):
        """Возвращает: 'right' | 'changed' | 'stuck' | 'dry'.
        retry=True — повторная попытка: память не обновляем (ответ мог быть на устаревшее)."""
        self.count += 1
        tried = set()
        shown = False
        if DEBUG:
            print(f"\n── Задание {self.count}: {task['question']}")
        while True:
            if not self._same(task):
                return "changed"                # задание уже сменилось
            cur = self.feed.task
            ranked = rank_buttons(cur["cands"])
            if DEBUG and not shown:
                show_ranking(ranked)
                shown = True
            options = [c for c in ranked if c["text"] not in tried]
            if not options:
                return "stuck"
            c = options[0]

            if not self.live:
                print(f"   (пробный режим) выбрал бы: {c['text']}")
                return "dry"

            await self.pacer.wait()
            if not self._same(task):            # пока ждали, задание сменилось
                return "changed"
            fresh = next((x for x in self.feed.task["cands"] if x["text"] == c["text"]), None)
            if fresh is None:
                return "changed"

            print(f"   Нажимаю (score={c['score']}): {c['text']!r}")
            version = self.feed.version
            ans = await self.click(fresh["button"])
            self.pacer.mark_click()
            tried.add(c["text"])
            verdict = classify_answer(ans)

            if verdict == "wrong":
                if not retry:
                    remember(c["text"], right=False)
                self.pacer.on_wrong()
                print("   [!] Неверно. Пробую следующий вариант...")
                await asyncio.sleep(WRONG_ANSWER_DELAY)
                continue

            # верно, либо бот ничего не сказал — ждём, пока появится новое задание
            changed = await self.feed.wait_change(version, RESULT_TIMEOUT)
            if not changed and verdict is None:
                changed = await self.feed.wait_change(version, WAIT_NEXT_TASK)
            if changed or verdict == "right":
                if not retry:
                    remember(c["text"], right=True)
                self.pacer.on_right()
                return "right"
            return "stuck"

    async def loop(self):
        handled = None          # ключ задания, которое уже обработали
        handled_at = 0.0
        retry = False
        stuck = 0
        done = 0
        announced = False
        while done < MAX_TASKS:
            task = self.feed.task
            if task is None or task["key"] == handled:
                if task is None and not announced:
                    print("Жду задание от бота...")
                    announced = True
                wait = IDLE_RESYNC
                if self.live and task is not None:
                    left = handled_at + RETRY_AFTER - time.monotonic()
                    if left <= 0:               # то же задание висит слишком долго
                        handled, retry = None, True
                        continue
                    wait = max(0.1, min(IDLE_RESYNC, left))
                if not await self.feed.wait_change(self.feed.version, wait):
                    await self.refresh()
                continue
            announced = False
            handled = task["key"]
            result = await self.solve_task(task, retry=retry)
            retry = False
            handled_at = time.monotonic()
            if result == "right":
                done += 1
                stuck = 0
                if done % 10 == 0:
                    print("   " + self.pacer.stats())
            elif result == "stuck":
                stuck += 1
                self.pacer.on_stuck()
                print(f"   [!] Нет реакции на нажатие ({stuck}/{STUCK_LIMIT})")
                if stuck >= STUCK_LIMIT:
                    print("Слишком много сбоев подряд — останавливаюсь.")
                    break
                handled, retry = None, True     # попробуем это задание ещё раз
                await asyncio.sleep(1.0)
                await self.refresh()


def attach_handlers(client, entity, feed):
    async def on_msg(event):
        feed.update(event.message)
    client.add_event_handler(on_msg, events.NewMessage(chats=entity, incoming=True))
    client.add_event_handler(on_msg, events.MessageEdited(chats=entity, incoming=True))


# ------------------------- Настройки и запуск -------------------------
def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False)
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except OSError:
        pass


def load_config():
    cfg = {}
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
    if not cfg.get("api_id") or not cfg.get("api_hash"):
        print("Нужны api_id и api_hash: https://my.telegram.org -> API development tools.")
        while True:
            raw = input("api_id (число): ").strip()
            if raw.isdigit():
                cfg["api_id"] = int(raw)
                break
            print("api_id — это число, без пробелов.")
        cfg["api_hash"] = input("api_hash (длинная строка): ").strip()
        save_config(cfg)
    return cfg


async def pick_bot(client, cfg):
    saved = cfg.get("bot")
    if saved:
        try:
            return await client.get_entity(saved)
        except Exception as e:
            print(f"Не нашёл бота {saved!r}: {e.__class__.__name__}")

    print("\nИщу ботов в ваших чатах...")
    bots = []
    async for d in client.iter_dialogs(limit=200):
        if getattr(d.entity, "bot", False):
            bots.append(d)
    bots = bots[:20]

    ent = None
    if bots:
        print("Выберите бота с заданиями:")
        for i, d in enumerate(bots, 1):
            un = getattr(d.entity, "username", None)
            print(f"  {i}. {d.name}" + (f"  (@{un})" if un else ""))
        print("  0. ввести @username вручную")
        ans = input("Номер: ").strip()
        if ans.isdigit() and 1 <= int(ans) <= len(bots):
            ent = bots[int(ans) - 1].entity

    while ent is None:
        name = input("@username бота: ").strip()
        try:
            ent = await client.get_entity(name)
        except Exception as e:
            print(f"Не получилось найти ({e.__class__.__name__}). Попробуйте ещё раз.")

    cfg["bot"] = getattr(ent, "username", None) or ent.id
    save_config(cfg)
    return ent


async def main():
    global VERBOSE
    args = sys.argv[1:]

    if "--reset" in args:
        if os.path.exists(CONFIG_FILE):
            os.remove(CONFIG_FILE)
        print("Настройки удалены (вход в Telegram сохранён). Запустите скрипт снова.")
        return

    cfg = load_config()
    load_memory()

    client = TelegramClient(SESSION_FILE, cfg["api_id"], cfg["api_hash"])
    print("Подключаюсь к Telegram...")
    await client.start(
        phone=lambda: input("Номер телефона (+7XXXXXXXXXX): ").strip(),
        code_callback=lambda: input("Код из Telegram: ").strip(),
        password=lambda: getpass.getpass("Пароль двухэтапной защиты (ввод скрыт): "),
    )

    if "--live" in args:
        live = True
    elif "--dry" in args:
        live = False
    else:
        print("\nРежим работы:")
        print("  1 — пробный: показывает, что выбрал бы, но ничего не нажимает")
        print("  2 — рабочий: сам нажимает кнопки")
        live = input("Введите 1 или 2 [1]: ").strip() == "2"
    VERBOSE = not live

    entity = await pick_bot(client, cfg)
    feed, pacer = Feed(), Pacer()
    solver = Solver(client, entity, feed, pacer, live)
    attach_handlers(client, entity, feed)
    await solver.refresh()

    print("\nГотово. " + ("РАБОЧИЙ режим." if live else "ПРОБНЫЙ режим: сами нажимайте ответы в Telegram."))
    print("Остановить: Ctrl+C (в Termux — громкость вниз + C).")
    try:
        await solver.loop()
    finally:
        print("\n" + pacer.stats())
        await client.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nОстановлено.")
