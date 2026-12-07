# -*- coding: utf-8 -*-
"""
Бот для заданий на ударение (Telegram Desktop), версия 2.3 (ИСПРАВЛЕНА ОШИБКА tuple vs int).
"""

import time
import statistics
import numpy as np
import pyautogui
import pytesseract
from pytesseract import Output
from PIL import Image, ImageOps, ImageStat

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


# ---------- общие настройки ----------
pyautogui.PAUSE = 0.01

OCR_CONFIG = "--oem 1 --psm 6 -c preserve_interword_spaces=1"
OCR_CONFIG_ALT = "--oem 1 --psm 11 -c preserve_interword_spaces=1"

THRESHOLD = 150
MIN_CONF = 30

# ---------- координаты ----------
CHAT_BOTTOM_REGION = (560, 730, 470, 300)
MODAL_REGION = (750, 400, 420, 200)
MODAL_OK = (960, 520)
PARK = (200, 50)

# ---------- признаки ----------
QUESTION_WORDS = ("выбер", "ударени", "задание")


# ---------- параметры скорости ----------
TARGET_WPS = 2.0            # реалистичный максимум
START_INTERVAL = 0.5        # быстрый старт (не меньше 0.4!)
MAX_INTERVAL = 3.0          # разумный предел замедления
SPEEDUP = 0.82              # агрессивное ускорение
SLOWDOWN = 1.25             # мягкое замедление

# ---------- тайминги ----------
HOVER_WAIT = 0.02           # минимум
RESULT_TIMEOUT = 1.2        # МИНИМУМ для надёжности (было 3.0)
POLL_FAST = 0.03            # опрос экрана
OCR_POLL_INTERVAL = 0.1    # 80 мс — оптимально для OCR
OCR_RETRY_WAIT = 0.03       # между проходами OCR
WAIT_NEXT_TASK = 1.7        # Telegram успеет подгрузить задание

# ---------- OCR и сбор кнопок ----------
OCR_MAX_PASSES = 5          # 2 прохода — баланс скорости и точности
MERGE_Y_TOL = 16
MERGE_X_TOL = 60

# ---------- пиксельное определение ударения ----------
SNAP_SIZE = (96, 54)
STRESS_SCALE = 4
STRESS_MIN_RISE = 0.15
BOTTOM_DIFF_THRESHOLD = 5.0
MODAL_DIFF_THRESHOLD = 8.0
MODAL_GONE_THRESHOLD = 8.0

# ---------- защита от зависания ----------
STUCK_LIMIT = 10
MAX_TASKS = 1000000

# ---------- отладка ----------
DEBUG = True
DEBUG_IMAGES = False

# ============================================================
# БАЗА ЗНАНИЙ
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

# ------------------------- Основные функции -------------------------
def norm(s):
    s = s.lower().replace("ё", "е")
    return " ".join("".join(c if "а" <= c <= "я" or c == " " else " " for c in s).split())

def stress_positions(s):
    s = s.replace("Ё", "Е").replace("ё", "е")
    out = []
    idx = 0
    for ch in s:
        if "а" <= ch <= "я":
            idx += 1
        elif "А" <= ch <= "Я":
            out.append(idx)
            idx += 1
    return tuple(out)

BASE = {}
for w in KNOWLEDGE_RAW.replace("\n", " ").split(","):
    w = w.strip()
    if w:
        BASE.setdefault(norm(w), []).append((w, stress_positions(w)))

WRONG_MEMORY = set()
RIGHT_MEMORY = {}

VOWELS = set("аеёиоуыэюя")
ASC_LETTERS = set("бфйё")     
DESC_LETTERS = set("друфцщ")  

def binarize(shot, scale, threshold):
    img = ImageOps.grayscale(shot)
    img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)
    img = ImageOps.autocontrast(img)
    if ImageStat.Stat(img).mean[0] < 128:
        img = ImageOps.invert(img)
    return np.array(img) < threshold

def split_at_valley(ink, a, b):
    prof = ink[:, a:b+1].sum(axis=0)
    w = b - a + 1
    lo, hi = int(w*0.25), int(w*0.75)
    seg = prof[lo:hi]
    if len(seg) == 0:
        m = (a+b)//2
    else:
        m = a + lo + int(np.argmin(seg))
    return [[a, m], [m+1, b]]

def segment_letters(ink, word):
    row_frac = ink.mean(axis=1)
    ink = ink.copy()
    ink[row_frac > 0.85] = False

    cols = ink.any(axis=0)
    runs, start = [], None
    for x, v in enumerate(cols):
        if v and start is None:
            start = x
        if not v and start is not None:
            runs.append([start, x - 1])
            start = None
    if start is not None:
        runs.append([start, len(cols) - 1])
    runs = [r for r in runs if r[1] - r[0] >= 1]

    if not runs:
        return None, ink

    pieces = [2 if ch == "ы" else 1 for ch in word]
    total = sum(pieces)

    if len(runs) < total and "ы" in word:
        med = statistics.median(r[1]-r[0] for r in runs)
        narrow = sum(1 for r in runs if r[1]-r[0] < 0.45*med)
        if narrow < word.count("ы"):
            pieces = [1]*len(word)
            total = len(word)

    guard = 0
    while len(runs) > total and len(runs) > 1 and guard < 20:
        guard += 1
        gaps = [runs[i+1][0]-runs[i][1] for i in range(len(runs)-1)]
        i = gaps.index(min(gaps))
        runs[i:i+2] = split_at_valley(ink, *runs[i])
        
    guard = 0
    while len(runs) < total and guard < 20:
        guard += 1
        widths = [r[1]-r[0] for r in runs]
        i = widths.index(max(widths))
        runs[i:i+1] = split_at_valley(ink, *runs[i])
        
    if len(runs) != total:
        return None, ink
        
    out, k = [], 0
    for p in pieces:
        out.append([runs[k][0], runs[k + p - 1][1]])
        k += p
    return out, ink

def detect_stress_pixels(crop, word):
    if not crop or not word:
        return -1
    for thr in (150, 120, 180):
        try:
            r = detect_stress_once(crop, word, thr)
        except Exception:
            r = None
        if r is not None:
            return r
    return -1

def detect_stress_once(shot, word, threshold):
    ink = binarize(shot, STRESS_SCALE, threshold)
    runs, ink = segment_letters(ink, word)
    if runs is None:
        return None
    tops, bottoms = [], []
    for a, b in runs:
        rows = np.where(ink[:, a:b + 1].any(axis=1))[0]
        if len(rows) == 0:
            return None
        tops.append(int(rows[0]))
        bottoms.append(int(rows[-1]))
    
    xs = [t for t, ch in zip(tops, word) if ch not in ASC_LETTERS] or tops
    bs = [b for b, ch in zip(bottoms, word) if ch not in DESC_LETTERS] or bottoms
    xline = statistics.median(xs)
    baseline = statistics.median(bs)
    xh = max(baseline - xline, 1)
    
    best, best_rise = None, 0.0
    for i, ch in enumerate(word):
        if ch not in VOWELS:
            continue
        rise = (xline - tops[i]) / xh
        if rise > best_rise:
            best, best_rise = i, rise
            
    if best is None or best_rise < STRESS_MIN_RISE:
        return None
    return best

def detect_stress_pixel(shot, word):
    res = detect_stress_pixels(shot, word)
    return res if res is not None else -1

# ============================ вспомогательные функции ===============================

def region_snapshot(region, size=SNAP_SIZE):
    img = pyautogui.screenshot(region=region).convert("L")
    img = img.resize(size, Image.NEAREST)
    return img.tobytes()

def snapshot_diff(a, b):
    if a is None or b is None or len(a) != len(b):
        return 255.0
    x = np.frombuffer(a, dtype=np.uint8).astype(np.int16)
    y = np.frombuffer(b, dtype=np.uint8).astype(np.int16)
    return float(np.abs(x - y).mean())

def ocr_lines(region, scale, debug_name, config=OCR_CONFIG, with_boxes=False):
    shot = pyautogui.screenshot(region=region)
    img = ImageOps.grayscale(shot)
    img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)
    img = ImageOps.autocontrast(img)
    if ImageStat.Stat(img).mean[0] < 128:
        img = ImageOps.invert(img)
    if DEBUG_IMAGES:
        img.save(debug_name)

    data = pytesseract.image_to_data(img, lang="rus", config=config, output_type=Output.DICT)

    groups = {}
    for i, word in enumerate(data["text"]):
        word = word.strip()
        if not word or float(data["conf"][i]) < MIN_CONF:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        g = groups.setdefault(key, {"words": [], "xs": [], "ys": [], "boxes": []})
        g["words"].append(word)
        g["xs"].append(data["left"][i] + data["width"][i] / 2)
        g["ys"].append(data["top"][i] + data["height"][i] / 2)
        g["boxes"].append((word, data["left"][i] / scale, data["top"][i] / scale,
                           data["width"][i] / scale, data["height"][i] / scale))

    result = []
    for g in groups.values():
        cx = sum(g["xs"]) / len(g["xs"]) / scale + region[0]
        cy = sum(g["ys"]) / len(g["ys"]) / scale + region[1]
        if with_boxes:
            result.append(( " ".join(g["words"]), cx, cy, g["boxes"], shot))
        else:
            result.append(( " ".join(g["words"]), cx, cy))
    return sorted(result, key=lambda r: r[2])

def is_question(text):
    n = norm(text)
    return any(w in n for w in QUESTION_WORDS)

def is_junk(text):
    n = norm(text)
    return "верно" in n or "неверно" in n or "попробуй" in n or "режим" in n

def buttons_norm(buttons):
    return tuple(sorted(norm(c["text"]) for c in buttons))

# ============================================================
# Оценка вероятности варианта
# ============================================================
def score_for(text, pixel_stress_idx=-1):
    if pixel_stress_idx is None:
        pixel_stress_idx = -1
        
    n = norm(text)
    if n not in BASE:
        return 0
    
    obs = (pixel_stress_idx,) if pixel_stress_idx >= 0 else stress_positions(text)
    
    if obs and (n, obs) in WRONG_MEMORY:
        return 0
    
    best = 0
    for original, base_stress in BASE[n]:
        if text.strip() == original:
            best = max(best, 100)
            continue
        
        if not obs or obs == (-1,):
            value = 60
        elif obs == base_stress:
            value = 100
        elif len(obs) == 1 and len(base_stress) == 1:
            value = 10
        else:
            value = 50
        
        best = max(best, value)
    
    return best

def rank_buttons(buttons):
    ranked = []
    for idx, c in enumerate(buttons):
        item = dict(c)
        item["id"] = idx
        
        pixel_stress = c.get('pixel_stress', -1)
        if pixel_stress is None:
            pixel_stress = -1
            
        item["score"] = score_for(c["text"], pixel_stress)
        
        # ИСПРАВЛЕНИЕ: stress всегда число (int), не кортеж
        if pixel_stress >= 0:
            item["stress"] = pixel_stress
            item["stress_src"] = "pixel"
        else:
            ocr_stress = stress_positions(c["text"])
            item["stress"] = ocr_stress[0] if ocr_stress else -1
            item["stress_src"] = "ocr"
            
        ranked.append(item)
    
    ranked.sort(key=lambda r: -r["score"])
    
    for new_idx, item in enumerate(ranked):
        item["id"] = new_idx
        
    return ranked

# ============================================================
# Сбор вариантов под вопросом
# ============================================================
def make_candidate(text, x, y, shot, boxes):
    pixel_stress = -1
    if boxes and len(boxes) == 1:
        w, bx, by, bw, bh = boxes[0]
        try:
            crop = shot.crop((max(0, int(bx)-5), max(0, int(by)-5), int(bx+bw)+5, int(by+bh)+5))
            res = detect_stress_pixel(crop, w)
            if res is not None and res >= 0:
                pixel_stress = res
        except Exception:
            pass
            
    return {
        "text": text,
        "x": x,
        "y": y,
        "n": norm(text),
        "pixel_stress": pixel_stress,
    }

def merge_candidate(pool, cand):
    for old in pool:
        if abs(old["y"] - cand["y"]) <= MERGE_Y_TOL and abs(old["x"] - cand["x"]) <= MERGE_X_TOL:
            cand_score = score_for(cand["text"], cand.get('pixel_stress', -1))
            old_score = score_for(old["text"], old.get('pixel_stress', -1))
            if cand_score > old_score:
                old["text"] = cand["text"]
                old["n"] = cand["n"]
                old["pixel_stress"] = cand.get('pixel_stress', -1)
            return
    pool.append(cand)

def read_task(verbose=False, max_passes=OCR_MAX_PASSES):
    pool = []
    last_question = None
    
    for attempt in range(max_passes):
        cfg = OCR_CONFIG_ALT if attempt % 2 else OCR_CONFIG
        dbg = f"ocr_bottom_{attempt}.png"
        
        lines = ocr_lines(CHAT_BOTTOM_REGION, 3, dbg, cfg, with_boxes=True)
        
        clean_lines = [(t, x, y, boxes, shot) for t, x, y, boxes, shot in lines if not is_junk(t)]
        
        if verbose:
            print(f"   [OCR проход {attempt + 1}]:", [t for t, _, _, _, _ in clean_lines])
        
        questions = [(t, x, y, boxes, shot) for t, x, y, boxes, shot in clean_lines if is_question(t)]
        if questions:
            q_text, _, q_y, _, _ = max(questions, key=lambda r: r[2])
            last_question = q_text
            
            for t, x, y, boxes, shot in clean_lines:
                if y > q_y + 5 and norm(t):
                    merge_candidate(pool, make_candidate(t, x, y, shot, boxes))
        else:
            if len(clean_lines) >= 2:
                last_question = clean_lines[0][0] if clean_lines else "Задание"
                for t, x, y, boxes, shot in clean_lines[1:]:
                    if norm(t):
                        merge_candidate(pool, make_candidate(t, x, y, shot, boxes))
        
        time.sleep(OCR_RETRY_WAIT)
    
    if len(pool) >= 1:
        pool.sort(key=lambda c: (c["y"], c["x"]))
        return last_question or "Задание", pool
    
    return None

# ============================ класс Pacer ===============================
class Pacer:
    def __init__(self):
        self.min_interval = 1.0 / TARGET_WPS
        self.interval = START_INTERVAL
        self.last_click = 0.0
        self.right = 0
        self.wrong = 0
        self.started = time.time()

    def wait(self):
        dt = self.interval - (time.time() - self.last_click)
        if dt > 0:
            time.sleep(dt)

    def mark_click(self):
        self.last_click = time.time()

    def on_right(self):
        self.right += 1
        self.interval = max(self.min_interval, self.interval * SPEEDUP)

    def on_wrong(self):
        self.wrong += 1
        self.interval = min(MAX_INTERVAL, self.interval * SLOWDOWN)

    def on_stuck(self):
        self.interval = min(MAX_INTERVAL, self.interval * 1.3)

    def stats(self):
        el = max(time.time() - self.started, 1e-6)
        return (f"темп {self.right / el:.2f} слов/с, интервал {self.interval:.2f} с "
                f"(цель {self.min_interval:.2f} с), верно {self.right}, неверно {self.wrong}")

# ============================ управление мышью ============================
def park_mouse():
    pyautogui.moveTo(*PARK, duration=0)
    time.sleep(HOVER_WAIT)

def click(x, y):
    pyautogui.click(x, y)
    park_mouse()

# ============================ модальное окно ===============================
def modal_appeared(modal_base):
    if snapshot_diff(region_snapshot(MODAL_REGION), modal_base) < MODAL_DIFF_THRESHOLD:
        return False
    lines = ocr_lines(MODAL_REGION, 2, "ocr_modal.png")
    if any("неверн" in norm(t) for t, _, _ in lines):
        return True
    time.sleep(0.05)
    lines = ocr_lines(MODAL_REGION, 2, "ocr_modal.png")
    return any("неверн" in norm(t) for t, _, _ in lines)

def close_modal(modal_base):
    click(*MODAL_OK)
    deadline = time.time() + 0.5
    while time.time() < deadline:
        if snapshot_diff(region_snapshot(MODAL_REGION), modal_base) < MODAL_GONE_THRESHOLD:
            return True
        time.sleep(POLL_FAST)
    pyautogui.press("esc")
    park_mouse()
    return True

# ============================ ожидание результата ========================
def wait_click_result(modal_base, bottom_base, old_norm, timeout):
    start = time.time()
    next_ocr = start + 0.15
    prev_snap = bottom_base
    while time.time() - start < timeout:
        if modal_appeared(modal_base):
            return "wrong", None
        now = time.time()
        if now >= next_ocr:
            snap = region_snapshot(CHAT_BOTTOM_REGION)
            changed = snapshot_diff(snap, bottom_base) > BOTTOM_DIFF_THRESHOLD
            stable = snapshot_diff(snap, prev_snap) < BOTTOM_DIFF_THRESHOLD
            prev_snap = snap
            if changed and stable:
                task = read_task(verbose=False, max_passes=1)
                if task and buttons_norm(task[1]) != old_norm:
                    return "right", task
            next_ocr = time.time() + OCR_POLL_INTERVAL
        time.sleep(POLL_FAST)
    return "timeout", None

def wait_for_new_task(old_norm, timeout=WAIT_NEXT_TASK):
    deadline = time.time() + timeout
    while time.time() < deadline:
        task = read_task(verbose=False, max_passes=1)
        if task and buttons_norm(task[1]) != old_norm:
            return task
        time.sleep(0.2)
    return None

# ============================ решение задания ============================
def solve_task(buttons, pacer):
    ranked = rank_buttons(buttons)
    cur_norm = buttons_norm(buttons)

    if DEBUG:
        print("   [Ранжирование]:")
        for c in ranked:
            print(f"      id={c['id']} score={c['score']:3d} stress={c['stress']} ({c['stress_src']}) text={c['text']!r}")

    for c in ranked:
        pacer.wait()
        modal_base = region_snapshot(MODAL_REGION)
        bottom_base = region_snapshot(CHAT_BOTTOM_REGION)

        print(f"   Нажимаю id={c['id']} (score={c['score']}): {c['text']!r}")
        click(c["x"], c["y"])
        pacer.mark_click()

        result, new_task = wait_click_result(modal_base, bottom_base, cur_norm, RESULT_TIMEOUT)

        if result == "wrong":
            print(f"   ✗ Неверно: {c['text']!r}")
            pacer.on_wrong()
            stress_val = c.get("stress", -1)
            # ИСПРАВЛЕНИЕ: stress_val теперь всегда int
            if stress_val >= 0:
                WRONG_MEMORY.add((c["n"], (stress_val,)))
            close_modal(modal_base)
            time.sleep(0.2)
            continue

        print(f"   ✓ Правильный ответ: {c['text']!r}")
        pacer.on_right()
        stress_val = c.get("stress", -1)
        if stress_val >= 0:
            RIGHT_MEMORY[c["n"]] = (stress_val,)
        if result == "timeout":
            new_task = wait_for_new_task(cur_norm)
        return True, new_task

    return False, None

# ============================ основной цикл ===============================
def main():
    print("У тебя 5 секунд, чтобы открыть Telegram Desktop на переднем плане...")
    time.sleep(5)
    park_mouse()

    pacer = Pacer()
    task = read_task(verbose=DEBUG)
    if task is None:
        print("Вопрос с вариантами не найден. Проверь CHAT_BOTTOM_REGION.")
        return

    task_no = 0
    stuck_count = 0

    while task_no < MAX_TASKS:
        q_text, buttons = task
        cur_norm = buttons_norm(buttons)
        task_no += 1

        print(f"\n=== Задание {task_no}: {q_text}   [{pacer.stats()}]")
        print(f"   Найдено вариантов: {len(buttons)} ->", [c["text"] for c in buttons])

        ok, next_task = solve_task(buttons, pacer)
        if not ok:
            print("Все варианты исчерпаны. Перечитываю экран...")
            time.sleep(0.5)
            next_task = wait_for_new_task(cur_norm)

        if next_task is None:
            stuck_count += 1
            pacer.on_stuck()
            print(f"   [!] Новое задание не появилось. Попытка {stuck_count}/{STUCK_LIMIT}")
            if stuck_count >= STUCK_LIMIT:
                print("Задание не меняется. Останавливаюсь.")
                break
            time.sleep(0.5)
            task = None
            for _ in range(3):
                task = read_task(verbose=DEBUG)
                if task is not None:
                    break
                time.sleep(0.15)
            if task is None:
                print("Не удалось прочитать задание. Останавливаюсь.")
                break
        else:
            stuck_count = 0
            task = next_task

    print(f"\nРабота завершена. Обработано заданий: {task_no}. {pacer.stats()}")
    
if __name__ == "__main__":
    main()
    input("Готово. Нажми Enter, чтобы закрыть окно...")