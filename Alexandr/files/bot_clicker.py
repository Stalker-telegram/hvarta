import time
import pyautogui
import pytesseract
from pytesseract import Output
from PIL import Image, ImageOps, ImageStat

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ---------- общие настройки ----------
pyautogui.PAUSE = 0.01

OCR_CONFIG = "--oem 1 --psm 6 -c preserve_interword_spaces=1"
OCR_CONFIG_ALT = "--oem 1 --psm 11 -c preserve_interword_spaces=1"

THRESHOLD = 150                             # порог бинаризации, None = выключить
MIN_CONF = 30                               # минимальная уверенность OCR для слова

# ---------- координаты (left, top, width, height) по скриншоту 1920x1080 ----------
CHAT_BOTTOM_REGION = (45, 600, 315, 400)    # нижняя часть чата: вопрос + варианты ответа
MODAL_REGION = (790, 460, 340, 150)         # всплывающее окно "Неверно!"
MODAL_OK = (1066, 552)                      # кнопка OK в окне
PARK = (1500, 500)                          # пустое место, куда уводим мышь

# ---------- признаки ----------
QUESTION_WORDS = ("выбер", "ударени")       # части строки вопроса "Задание N. Выберите правильное ударение:"

# ---------- тайминги ----------
HOVER_WAIT = 0.05                           # пауза после ухода мыши, сек
WAIT_RESULT = 1.5                           # максимум ждём окно "Неверно!" после клика, сек
MIN_RESULT_WAIT = 0.45                      # минимум ждём перед ранним выходом при изменении чата, сек
WAIT_NEXT_TASK = 1.2                        # сколько ждём визуальную смену задания, сек
POLL_FAST = 0.04                            # частота быстрой проверки пикселей, сек
OCR_RETRY_WAIT = 0.05                       # пауза между проходами OCR, сек

# ---------- OCR и сбор кнопок ----------
OCR_MAX_PASSES = 6                          # максимум проходов OCR для полного чтения задания
MERGE_Y_TOL = 14                            # допуск по вертикали для "одна и та же кнопка", пикс
MERGE_X_TOL = 55                            # допуск по горизонтали, пикс

# ---------- пиксельная детекция изменений ----------
SNAP_SIZE = (96, 54)                        # размер миниатюры региона для быстрой проверки
BOTTOM_CHANGE_THRESHOLD = 2.5               # минимальное изменение низа чата, чтобы считать "что-то поменялось"
BOTTOM_SUCCESS_THRESHOLD = 8.0              # сильное изменение низа чата для раннего выхода "верно"
MODAL_DIFF_THRESHOLD = 5.0                  # изменение области модального окна, чтобы проверить OCR
MODAL_GONE_THRESHOLD = 5.0                  # изменение области модального окна, чтобы считать окно закрытым

# ---------- защита от зависания ----------
STUCK_LIMIT = 20                            # сколько неопределённых повторов подряд допустить перед остановкой

# ---------- ограничения ----------
MAX_TASKS = 1000000                       # максимум заданий за запуск

# ---------- отладка ----------
DEBUG = True                                # печатать события в консоль
DEBUG_IMAGES = False                        # True, если нужны ocr_bottom.png / ocr_modal.png

# ============================================================
#  БАЗА ЗНАНИЙ: слова с правильными ударениями
#  Заглавная буква = ударный слог
# ============================================================
KNOWLEDGE_RAW = """
аэропОрты, бАнты, бОроду, бухгАлтеров, вероисповЕдание, водопровОд, газопровОд,
граждАнство, дефИс, дешевИзна, диспансЕр, договорЁнность, докумЕнт, досУг, еретИк,
жалюзИ, знАчимость, Иксы, каталОг, квартАл, киломЕтр, кОнусов, корЫсть, крАны,
кремЕнь, кремнЯ, лЕкторов, лОктя, локтЕй, лыжнЯ, мЕстностей, намЕрение, нЕдруг,
недУг, некролОг, нЕнависть, нефтепровОд, новостЕй, нОгтя, ногтЕй, Отзыв (о книге),
отзЫв (посла), Отрочество, партЕр, портфЕль, придАное, призЫв, свЁкла, сирОты,
созЫв, сосредотОчение, срЕдства, стАтуя, столЯр, тамОжня, тОрты, тУфля, цемЕнт,
цЕнтнер, цепОчка, шАрфы, шофЁр, экспЕрт, вернА, знАчимый, красИвее, красИвейший,
кУхонный, ловкА, мозаИчный, оптОвый, прозорлИвый, прозорлИва, слИвовый, бралА,
бралАсь, взялА, взялАсь, влилАсь, ворвалАсь, воспринЯть, воспринялА, воссоздалА,
вручИт, гналА, гналАсь, добралА, добралАсь, дождалАсь, дозвонИтся, дозИровать,
ждалА, закУпорить, занЯть, зАнял, занялА, зАняли, заперлА, запломбировАть, защемИт,
звалА, звонИт, кАшлянуть, клАла, клЕить, крАлась, кровоточИть, лгалА, лилА, лилАсь,
наделИт, надорвалАсь, назвалАсь, накренИтся, налилА, нарвалА, начАть, нАчал, началА,
нАчали, обзвонИт, облегчИть, облегчИт, облилАсь, обнялАсь, обогналА, ободралА,
ободрИть, ободрИт, ободрИться, ободрИтся, обострИть, одолжИть, одолжИт, озлОбить,
оклЕить, окружИт, опОшлить, освЕдомиться, освЕдомится, отбылА, отдалА, откУпорить,
отозвалА, отозвалАсь, перезвонИт, перелилА, плодоносИть, пломбировАть, повторИт,
позвалА, позвонИт, полилА, положИть, положИл, понЯть, понялА, послАла, прибЫть,
прИбыл, прибылА, прИбыли, принЯть, прИнял, принялА, прИняли, рвалА, сверлИт, снялА,
создалА, сорвалА, убралА, углубИть, укрепИт, чЕрпать, щемИт, щЁлкать, довезЁнный,
зАгнутый, зАнятый, занятА, зАпертый, заселЁнный, заселенА, кровоточАщий, нажИвший,
налИвший, нанЯвшийся, начАвший, нАчатый, низведЁнный, облегчЁнный, ободрЁнный,
обострЁнный, отключЁнный, повторЁнный, поделЁнный, понЯвший, прИнятый, принятА,
приручЁнный, прожИвший, снятА, сОгнутый, углублЁнный, закУпорив, начАв, начАвшись,
отдАв, понЯв, прибЫв, создАв, вОвремя, дОверху, дОнизу, дОсуха, зАсветло, надОлго,
ненадОлго
"""


# ---------- нормализация ----------
def norm(s):
    """Нижний регистр, ё->е, только русские буквы и пробелы."""
    s = s.lower().replace("ё", "е")
    return " ".join(
        "".join(c if "а" <= c <= "я" or c == " " else " " for c in s).split()
    )


def stress_positions(s):
    """Номера заглавных букв среди всех букв, с нуля."""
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


# База: нормализованное слово -> список (оригинал, позиция ударения)
BASE = {}
for w in KNOWLEDGE_RAW.replace("\n", " ").split(","):
    w = w.strip()
    if w:
        BASE.setdefault(norm(w), []).append((w, stress_positions(w)))

# Память об ошибках между заданиями: (нормализованное слово, позиция ударения)
WRONG_MEMORY = set()

if DEBUG:
    print(f"[База знаний]: загружено {sum(len(v) for v in BASE.values())} слов.")


# ============================================================
#  Оценка вероятности варианта
# ============================================================
def score_for(text):
    """
    100 — ударение совпадает с базой или точное совпадение с оригиналом
     60 — слово есть в базе, но OCR не увидел заглавную букву
     50 — слово в базе, заглавных букв несколько
     10 — слово в базе, но ударение стоит в другом месте
      0 — слова нет в базе либо такой вариант уже отмечен как неверный
    """
    n = norm(text)
    if n not in BASE:
        return 0

    obs = stress_positions(text)
    if obs and (n, obs) in WRONG_MEMORY:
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


def rank_buttons(buttons):
    """Сортирует кнопки по убыванию вероятности, каждой выдаёт уникальный id."""
    ranked = []
    for idx, c in enumerate(buttons):
        item = dict(c)
        item["id"] = idx
        item["score"] = score_for(c["text"])
        ranked.append(item)
    ranked.sort(key=lambda r: -r["score"])
    return ranked


# ============================================================
#  Быстрые снимки регионов
# ============================================================
def region_snapshot(region, size=SNAP_SIZE):
    """Маленькая чёрно-белая копия региона для быстрого сравнения."""
    img = pyautogui.screenshot(region=region).convert("L")
    img = img.resize(size, Image.NEAREST)
    return img.tobytes()


def snapshot_diff(a, b):
    """Средняя разница между двумя снимками, 0..255."""
    if not a or not b or len(a) != len(b):
        return 255.0
    total = 0
    for x, y in zip(a, b):
        total += abs(x - y)
    return total / len(a)


# ============================================================
#  OCR-функции
# ============================================================
def grab(region):
    return pyautogui.screenshot(region=region)


def preprocess(shot, scale):
    img = ImageOps.grayscale(shot)
    img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)
    img = ImageOps.autocontrast(img)

    if ImageStat.Stat(img).mean[0] < 128:   # тёмная тема
        img = ImageOps.invert(img)

    if THRESHOLD is not None:
        img = img.point(lambda p: 255 if p > THRESHOLD else 0)

    return img


def ocr_lines(region, scale, debug_name, config=OCR_CONFIG):
    """Список (текст, x, y) в координатах экрана, отсортированный по y."""
    img = preprocess(grab(region), scale)

    if DEBUG_IMAGES:
        img.save(debug_name)

    data = pytesseract.image_to_data(
        img, lang="rus", config=config, output_type=Output.DICT
    )

    groups = {}
    for i, word in enumerate(data["text"]):
        word = word.strip()
        if not word or float(data["conf"][i]) < MIN_CONF:
            continue

        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        g = groups.setdefault(key, {"words": [], "xs": [], "ys": []})
        g["words"].append(word)
        g["xs"].append(data["left"][i] + data["width"][i] / 2)
        g["ys"].append(data["top"][i] + data["height"][i] / 2)

    ox, oy = region[0], region[1]
    result = []
    for g in groups.values():
        cx = sum(g["xs"]) / len(g["xs"]) / scale + ox
        cy = sum(g["ys"]) / len(g["ys"]) / scale + oy
        result.append((" ".join(g["words"]), cx, cy))

    return sorted(result, key=lambda r: r[2])


def is_question(text):
    n = norm(text)
    return any(w in n for w in QUESTION_WORDS)


# ============================================================
#  Сбор вариантов под вопросом
# ============================================================
def make_candidate(text, x, y):
    return {
        "text": text,
        "x": x,
        "y": y,
        "n": norm(text),
        "stress": stress_positions(text),
    }


def merge_candidate(pool, cand):
    """
    Дублем считается находка почти в той же точке экрана.
    Одинаковый текст в другой точке = другая кнопка.
    """
    for old in pool:
        if (
            abs(old["y"] - cand["y"]) <= MERGE_Y_TOL and
            abs(old["x"] - cand["x"]) <= MERGE_X_TOL
        ):
            if score_for(cand["text"]) > score_for(old["text"]):
                old["text"] = cand["text"]
                old["n"] = cand["n"]
                old["stress"] = cand["stress"]
            return

    pool.append(cand)


def read_task(verbose=False):
    """
    Читает вопрос и все варианты под ним.
    Делает несколько OCR-проходов, но останавливается раньше,
    если два прохода подряд не дали новых кнопок.
    """
    pool = []
    last_question = None
    no_new = 0

    for attempt in range(OCR_MAX_PASSES):
        alt = (attempt % 2 == 1)
        cfg = OCR_CONFIG_ALT if alt else OCR_CONFIG
        dbg = "ocr_bottom_alt.png" if alt else "ocr_bottom.png"

        lines = ocr_lines(CHAT_BOTTOM_REGION, 3, dbg, cfg)

        if verbose:
            print(f"   [OCR проход {attempt + 1} ({'psm 11' if alt else 'psm 6'})]:",
                  [t for t, _, _ in lines])

        questions = [(t, x, y) for t, x, y in lines if is_question(t)]
        if not questions:
            time.sleep(OCR_RETRY_WAIT)
            continue

        q_text, _, q_y = max(questions, key=lambda r: r[2])   # самый нижний вопрос
        last_question = q_text

        old_len = len(pool)

        for t, x, y in lines:
            if y > q_y + 5 and norm(t) and not is_question(t):
                merge_candidate(pool, make_candidate(t, x, y))

        if len(pool) == old_len:
            no_new += 1
        else:
            no_new = 0

        # Если два прохода подряд ничего нового не нашли и кнопки уже есть,
        # считаем сбор завершённым.
        if no_new >= 2 and len(pool) >= 2:
            break

        time.sleep(OCR_RETRY_WAIT)

    if last_question is not None and pool:
        pool.sort(key=lambda c: (c["y"], c["x"]))
        return last_question, pool

    return None


def buttons_norm(buttons):
    """Отпечаток набора вариантов, без учёта порядка."""
    return tuple(sorted(norm(c["text"]) for c in buttons))


# ============================================================
#  Мышь и клики
# ============================================================
def park_mouse():
    pyautogui.moveTo(*PARK, duration=0)
    time.sleep(HOVER_WAIT)


def click(x, y):
    pyautogui.click(x, y)
    park_mouse()


# ============================================================
#  Быстрая проверка модального окна
# ============================================================
def modal_appeared(modal_base):
    """
    Сначала сравниваем пиксели. Если область модального окна не изменилась,
    OCR не делаем. Если изменилась — проверяем текстом.
    """
    if snapshot_diff(region_snapshot(MODAL_REGION), modal_base) < MODAL_DIFF_THRESHOLD:
        return False

    lines = ocr_lines(MODAL_REGION, 2, "ocr_modal.png")
    if DEBUG:
        print("   [окно OCR]:", [t for t, _, _ in lines])

    if any("неверн" in norm(t) for t, _, _ in lines):
        return True

    time.sleep(0.06)

    if snapshot_diff(region_snapshot(MODAL_REGION), modal_base) < MODAL_DIFF_THRESHOLD:
        return False

    lines = ocr_lines(MODAL_REGION, 2, "ocr_modal.png")
    if DEBUG:
        print("   [окно OCR повтор]:", [t for t, _, _ in lines])

    return any("неверн" in norm(t) for t, _, _ in lines)


def close_modal(modal_clean_base):
    """Закрывает окно и ждёт по пикселям, что оно исчезло."""
    click(*MODAL_OK)

    deadline = time.time() + 0.8
    while time.time() < deadline:
        if snapshot_diff(region_snapshot(MODAL_REGION), modal_clean_base) < MODAL_GONE_THRESHOLD:
            return True
        time.sleep(POLL_FAST)

    # Запасной способ
    pyautogui.press("esc")
    park_mouse()

    deadline = time.time() + 0.5
    while time.time() < deadline:
        if snapshot_diff(region_snapshot(MODAL_REGION), modal_clean_base) < MODAL_GONE_THRESHOLD:
            return True
        time.sleep(POLL_FAST)

    return False


# ============================================================
#  Ожидание результата после клика
# ============================================================
def wait_click_result(bottom_base, modal_base):
    """
    Возвращает (result, bottom_changed):
      result='wrong' — появилось окно 'Неверно!'
      result='right' — окна нет
      bottom_changed — сильно изменился низ чата
    """
    start = time.time()
    bottom_changed = False
    next_modal_check = 0.0

    while time.time() - start < WAIT_RESULT:
        now = time.time()

        # Проверяем модальное окно не каждый кадр, а с маленьким интервалом
        if now >= next_modal_check:
            if modal_appeared(modal_base):
                return "wrong", False
            next_modal_check = now + 0.08

        # Проверяем, изменился ли низ чата
        if not bottom_changed:
            bottom_diff = snapshot_diff(
                region_snapshot(CHAT_BOTTOM_REGION),
                bottom_base
            )
            if bottom_diff > BOTTOM_SUCCESS_THRESHOLD:
                bottom_changed = True

        # Если низ чата сильно изменился и минимальное время прошло,
        # можно рано завершить ожидание.
        if bottom_changed and (time.time() - start) >= MIN_RESULT_WAIT:
            return "right", True

        time.sleep(POLL_FAST)

    return "right", bottom_changed


def wait_bottom_change(bottom_base, timeout=WAIT_NEXT_TASK):
    """Ждёт, пока низ чата визуально изменится."""
    deadline = time.time() + timeout
    stable = 0

    while time.time() < deadline:
        diff = snapshot_diff(region_snapshot(CHAT_BOTTOM_REGION), bottom_base)
        if diff > BOTTOM_CHANGE_THRESHOLD:
            stable += 1
            if stable >= 2:
                return True
        else:
            stable = 0

        time.sleep(POLL_FAST)

    return False


# ============================================================
#  Решение задания
# ============================================================
def solve_task(buttons):
    """
    Проверяет все кнопки в порядке убывания вероятности.
    Возвращает (ok, bottom_changed, bottom_base).
    """
    ranked = rank_buttons(buttons)
    failed_ids = set()

    if DEBUG:
        print("   [Ранжирование]:")
        for c in ranked:
            print(f"      id={c['id']} score={c['score']:3d} "
                  f"text={c['text']!r} pos=({c['x']:.0f}, {c['y']:.0f}) "
                  f"stress={c['stress']}")

    for c in ranked:
        if c["id"] in failed_ids:
            continue

        bottom_base = region_snapshot(CHAT_BOTTOM_REGION)
        modal_base = region_snapshot(MODAL_REGION)

        print(f"   Нажимаю id={c['id']} (score={c['score']}): {c['text']!r}")
        click(c["x"], c["y"])

        result, bottom_changed = wait_click_result(bottom_base, modal_base)

        if result == "right":
            print(f"   ✓ Правильный ответ: {c['text']!r}")
            return True, bottom_changed, bottom_base

        print(f"   ✗ Неверно, запоминаю id={c['id']} и пробую следующий.")
        failed_ids.add(c["id"])

        if c["stress"]:
            WRONG_MEMORY.add((c["n"], c["stress"]))

        close_modal(modal_base)

    return False, False, None


# ============================================================
#  Основной цикл
# ============================================================
def main():
    print("У тебя 5 секунд, чтобы открыть Telegram Desktop на переднем плане...")
    time.sleep(5)
    park_mouse()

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

        print(f"\n=== Задание {task_no}: {q_text}")
        print(f"   Найдено вариантов: {len(buttons)} ->",
              [c["text"] for c in buttons])

        if len(buttons) < 2:
            print("   ВНИМАНИЕ: найдена только одна кнопка. "
                  "Проверь CHAT_BOTTOM_REGION и при необходимости включи DEBUG_IMAGES=True.")

        ok, bottom_changed, bottom_base = solve_task(buttons)
        if not ok:
            print("Все найденные варианты исчерпаны, верный не найден. Останавливаюсь.")
            break

        # Если сильной смены низа чата ещё не видели, ждём её по пикселям.
        if not bottom_changed:
            bottom_changed = wait_bottom_change(bottom_base, WAIT_NEXT_TASK)

        time.sleep(0.05)

        # Читаем новое задание полноценным OCR.
        task = None
        for _ in range(3):
            task = read_task(verbose=DEBUG)
            if task is not None:
                break
            time.sleep(0.15)

        if task is None:
            print("Не удалось прочитать новое задание. Останавливаюсь.")
            break

        new_norm = buttons_norm(task[1])

        # Защита от зависания: если видимой смены не было и кнопки те же,
        # считаем повторы. Несколько повторов одного слова допустимы.
        if (not bottom_changed) and new_norm == cur_norm:
            stuck_count += 1
            if stuck_count >= STUCK_LIMIT:
                print(f"Задание не меняется {stuck_count} раз подряд. "
                      "Похоже, бот закончил. Останавливаюсь.")
                break
        else:
            stuck_count = 0

    else:
        print(f"Достигнут лимит MAX_TASKS = {MAX_TASKS}.")


if __name__ == "__main__":
    main()
    input("Готово. Нажми Enter, чтобы закрыть окно...")