"""tools/assistant ships without the uki package; these are the parts that work without the model."""

import datetime as dt
import hashlib
import importlib.util
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2] / "tools/assistant"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module", autouse=True)
def beside_each_other():
    """The assistant's files import each other by bare names, as in its own folder."""
    sys.path.insert(0, str(ROOT))
    yield
    sys.path.remove(str(ROOT))
    for name in ("prompt", "knowledge", "arithmetic"):
        sys.modules.pop(name, None)


@pytest.fixture(scope="module")
def bot():
    return load("assistant")


@pytest.mark.parametrize("text", ["Сен кімсің?", "сен кимсин", "Салем, калайсын?", "Қазақша айтшы", "Гравитация деген не?", "Абай туралы айт", "Шаршадым.", "Бал арасы не жасайды?", "комектесши", "Тек JSON қайтар, кілті \"city\""])
def test_kazakh_is_recognised_with_and_without_its_own_letters(text):
    assert load("prompt").is_kk(text)


@pytest.mark.parametrize("text", ["Ты кто?", "Привет! Как дела?", "Сколько стоит бар?", "Мама мыла раму", "hello", "", "Не бери в голову", "Кто такой Ким?", "Расскажи про Атланту", "Как переводится «үй»?", "погода"])
def test_other_languages_are_not_kazakh(text):
    assert not load("prompt").is_kk(text)


def test_prompt_language_date_and_wordless_questions():
    p, day = load("prompt"), dt.date(2026, 12, 24)
    assert "Бүгін: 24.12.2026, бейсенбі." in p.system_prompt("Бүгін қай күн?", today=day)
    assert "Сегодня: 24.12.2026, четверг." in p.system_prompt("Какой сегодня день?", today=day)
    assert p.system_prompt("ок", "Сәлем") == p.KK
    assert p.system_prompt("ок", "Привет") == p.system_prompt("ок") == p.RU
    assert p.system_prompt("2+2?", "Сәлем") == p.KK + "\nДәл есеп: 2 + 2 = 4."


def test_history_is_bounded_and_starts_with_the_user(bot):
    a = object.__new__(bot.Assistant)
    a.name = bot.BIG_NAME
    a.manners = {"p00": (Path("p00"), 1.0), "p03": (Path("p03"), 0.75)}
    talk = [{"role": r, "content": f"{i} " + "я" * 900} for i in range(20) for r in ("user", "assistant")]
    msgs = a.body([*talk, {"role": "user", "content": "Сен кімсің?"}], 5)["messages"]
    assert [m["role"] for m in msgs[:2]] == ["system", "user"]
    assert msgs[-1]["content"] == "Сен кімсің?"
    assert "Тек қазақ" in msgs[0]["content"]
    assert sum(len(m["content"]) for m in msgs[1:]) <= bot.HISTORY_CHARS
    assert len(a.body([{"role": "user", "content": "я" * 9000}], 5)["messages"]) == 2
    system = a.body([{"role": "user", "content": "кто ты"}], 5)["messages"][0]["content"]
    assert bot.BIG_NAME in system and bot.NAME not in system
    asked = (("", "Сәлем"), ("p03", "Сәлем"), ("p03", "Привет"))
    scales = [[x["scale"] for x in a.body([{"role": "user", "content": q}], 5, m)["lora"]] for m, q in asked]
    assert scales == [[0.0, 0.0], [0.0, 0.75], [0.0, 0.0]]  # a manner speaks its own language only


def test_json_only_requests_are_held_to_json(bot):
    a = object.__new__(bot.Assistant)
    a.name, a.manners = bot.NAME, {"p00": (Path("p00"), 1.0)}
    body = a.body([{"role": "user", "content": 'Верни только JSON с ключом "a": столица Перу?'}], 5, "p00")
    assert body["response_format"] == {"type": "json_object"} and body["lora"] == [{"id": 0, "scale": 0.0}]
    for q in ("Что такое JSON?", "Верни только JSON-массив из трёх чисел"):
        assert "response_format" not in a.body([{"role": "user", "content": q}], 5)


@pytest.mark.parametrize(("question", "expected"), [
    ("Сколько будет 347 умножить на 286?", "347 × 286 = 99242"), ("1284-ті 37-ге көбейтсе неше болады?", "1284 × 37 = 47508"),
    ("70-тен 25-ті алса неше қалады?", "70 − 25 = 45"), ("4 қосу 6 неше?", "4 + 6 = 10"), ("12,5*8", "12,5 × 8 = 100"),
    ("Сколько будет 1000 разделить на 7?", "1000 ÷ 7 ≈ 142,8571"), ("1 разделить на 0", ""), ("2+2*2", "2 + 2 × 2 = 6"), ("Что было в 1941-1945 годах?", ""),
    ("У Маши 10 конфет, она съела 4. Сколько осталось?", ""), ("Привет", ""),
    ("Сколько будет (3 + 4) * 5?", "(3 + 4) × 5 = 35"), ("2^10 неше болады?", "2^10 = 1024"), ("100 : 8", "100 ÷ 8 = 12,5"), ("5-8", "5 − 8 = −3"),
    ("20% от 350", "350 × 20% = 70"), ("Цена 350, скидка 20% от 350, сколько платить?", ""), ("350-дің 20 пайызы неше?", "350 × 20% = 70"), ("Корень из 144?", "√144 = 12"), ("Чему равен корень из 2?", "√2 ≈ 1,4142"),
    ("Найдите НОК чисел 12 и 18", "НОК (12; 18) = 36"), ("12 мен 32-нің ең үлкен ортақ бөлгішін табыңыз.", "НОД (12; 32) = 4"),
    ("Определите медиану числового ряда: 7; 4; 9; 4; 5; 8; 4; 9; 7.", "медиана (7; 4; 9; 4; 5; 8; 4; 9; 7) = 7"), ("Среднее арифметическое чисел 2, 3 и 7", "среднее (2; 3; 7) = 4"),
    ("Определите размах числового ряда 31; 29; 17; 54", "размах (31; 29; 17; 54) = 37"), ("Сан қатарының модасын табыңыз: 4; 4; 6; 7", "мода (4; 4; 6; 7) = 4"),
    ("Мода чисел 1, 2, 2, 3, 3?", ""), ("Какая была мода в 2020 и 2021?", ""), ("Определите разность между модой и размахом ряда: 17; 23; 23", ""),
    ("Определите разность между медианой и размахом ряда: 17; 23; 31", ""), ("Если НОК (а; 6) = а, где а > 6, найдите а.", ""), ("(1,234 – 0,1234) · 0,1 – 0,1", "(1,234 − 0,1234) × 0,1 − 0,1 = 0,01106"), ("0,00001 * 3", "0,00001 × 3 = 0,00003"), ("9^9^9", ""), ("(2+3", ""), ("5/0", ""), ("1941-1945", ""), ("Кто победил в войне 1941-1945?", ""), ("Найдите НОК (a; b), если a = 2 · 3 и b = 2 · 7.", ""),
])  # fmt: skip
def test_one_operation_is_calculated_by_the_program(question, expected):
    p = load("prompt")
    assert p.calculation(question) == expected
    assert p.system_prompt(question).count(expected or "\nТочный расчёт") == bool(expected)


def test_a_looping_answer_is_noticed(bot):
    assert bot.without_loop("Привет! " + "Честно говоря, " * 5) == "Привет! Честно говоря,"
    for text in ("Честно говоря, " * 3, "ха-ха-ха-ха-ха-ха", "10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160", "- " + "сүт, нан, май; " * 2):
        assert bot.without_loop(text) == text


def test_manner_files_carry_their_strength(bot, tmp_path):
    for name in ("p03@0.75.gguf", "p00@1.0.gguf", "notes.txt", "other.gguf"):
        (tmp_path / name).touch()
    assert {k: v[1] for k, v in bot.manners(tmp_path).items()} == {"p03": 0.75, "p00": 1.0}


def test_download_resumes_and_rejects_a_wrong_checksum(bot, tmp_path):
    src = tmp_path / "src.bin"
    src.write_bytes(b"uki" * 1000)
    good = hashlib.sha256(src.read_bytes()).hexdigest()
    assert bot.download(src.as_uri(), good, tmp_path / "a" / "m.bin").read_bytes() == src.read_bytes()
    with pytest.raises(SystemExit, match="с ошибкой"):
        bot.download(src.as_uri(), "0" * 64, tmp_path / "b.bin")
    assert not (tmp_path / "b.bin").exists()
    assert not (tmp_path / "b.bin.part").exists()


@pytest.fixture
def wiki(tmp_path):
    spec = importlib.util.spec_from_file_location("build_knowledge", ROOT.parents[1] / "benchmarks/build_knowledge.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pages = {
        "kk": [("Жер", "Жер — Күннен санағанда үшінші ғаламшар. Оның жалғыз серігі бар, ол Ай деп аталады."), ("Алматы", "Алматы — Қазақстанның ең ірі қаласы, бұрынғы астанасы.")],
        "ru": [("Барометр", "Барометр — прибор для измерения атмосферного давления, его изобрёл Торричелли."), ("Угра", "Стояние на реке Угре произошло в 1480 году между войсками Ивана III и хана Ахмата.")],
    }  # fmt: skip
    db = mod.sqlite3.connect(tmp_path / "wiki.db")
    db.executescript("CREATE TABLE meta(lang TEXT, passages INTEGER); CREATE TABLE dictionary(data BLOB);")
    db.execute("INSERT INTO dictionary VALUES (?)", (b"dictionary",))
    assert [mod.build(db, lang, iter(rows), b"dictionary") for lang, rows in pages.items()] == [2, 2]
    db.commit()
    db.close()
    return importlib.import_module("knowledge").Knowledge(tmp_path / "wiki.db")


def test_the_reference_is_found_in_other_word_forms_and_without_kazakh_letters(wiki):
    assert wiki.search("Каким прибором измеряют атмосферное давление?", "ru")[0].title == "Барометр"
    assert wiki.search("Жер Куннен санаганда нешинши галамшар?", "kk")[0].title == "Жер"
    assert wiki.search("Что это такое?", "ru") == [] == wiki.search("zzz", "kk")


def test_only_questions_of_fact_are_looked_up():
    p = load("prompt")
    for q in ("Столица Франции?", "Ең ұзын өзен қайсы?", "Какая планета третья от Солнца?", "Су мен ауа неден тұрады?", "В каком году началась Вторая мировая война?"):
        assert p.wants_reference(q) and not p.wants_steps(q)
    for q in ("Привет!", "Сен кімсің?", "сен кимсин", "Напиши стихи о весне", "«Су» сөзін орысшаға аудар.", "12*8", "Мне грустно сегодня", "Қорқып тұрмын.", "Только JSON: столица Перу", "ок"):
        assert not p.wants_reference(q)


def test_word_problems_are_solved_in_steps():
    p = load("prompt")
    for q in ("У Маши 10 конфет, она съела 4. Сколько осталось?", "Айгүлде 5 алма бар еді, 2-еуін берді. Неше алма қалды?"):
        assert p.wants_steps(q) and not p.wants_reference(q)
    for q in ("Что было с Казахстаном в 1941-1945 годах?", "Сколько будет 12 умножить на 3?", "Өсімдіктің биіктігі 50–150 сантиметр болатын түрі қайсы?"):
        assert not p.wants_steps(q)


def test_a_question_that_points_back_is_looked_up_with_the_one_before():
    p = load("prompt")
    assert p.search_text("А когда он умер?", "Кто такой Абай?") == "Кто такой Абай? А когда он умер?"
    assert p.search_text("Столица Франции?", "Кто такой Абай?") == p.search_text("Столица Франции?", "") == "Столица Франции?"


def test_the_reference_goes_into_the_last_question_only(bot, wiki):
    a = object.__new__(bot.Assistant)
    a.name, a.manners, a.knowledge = bot.NAME, {}, {"kk": wiki, "ru": wiki}
    talk = [{"role": "user", "content": "Привет"}, {"role": "assistant", "content": "Привет!"}, {"role": "user", "content": "Каким прибором измеряют атмосферное давление?"}]
    found = a.look_up(talk, "Барометром.")
    sent = a.body(talk, 5, found=found)["messages"]
    assert "Торричелли" in sent[-1]["content"] and sent[1]["content"] == "Привет" and "Торричелли" not in talk[-1]["content"]
    a.knowledge = {}
    assert a.look_up(talk, "") == []


def test_only_an_unsure_answer_is_checked(bot, wiki):
    a = object.__new__(bot.Assistant)
    a.name, a.manners, a.knowledge = bot.NAME, {}, {"kk": wiki, "ru": wiki}
    replies = {}

    def generate(body, sure, stop=None):
        checked = "Торричелли" in body["messages"][-1]["content"]
        sure += [("Термометром", replies["sure"]), (".", 0.0)] if not checked else []
        yield replies["second"] if checked else "Термометром."

    a.generate = generate
    ask = [{"role": "user", "content": "Каким прибором измеряют атмосферное давление?"}]
    replies.update(sure=-0.1, second="Барометром.")
    assert "".join(a.stream(ask)) == "Термометром."
    replies["sure"] = -9.0
    text = "".join(a.stream(ask))
    assert text.split("\r")[-1].split("\x1e")[0] == "Барометром." and "Барометр" in text.split("\x1e")[1]
    replies["second"] = "В отрывках нет информации об этом."
    assert "".join(a.stream(ask)).split("\r")[-1] == "Термометром.\x1e"
    assert "".join(a.stream([{"role": "user", "content": "Привет!"}])) == "Термометром."


def test_confidence_is_that_of_the_first_sentence(bot):
    assert bot.confidence([("Это", -1.0), (" река", -0.5), (" Нил", -0.5), (".", -0.25), (" Он", -9.0)]) == -2.25
    assert bot.confidence([]) == 0.0


def test_a_reference_in_two_parts_is_put_together_only_when_whole(tmp_path):
    import sqlite3

    find = load("assistant").reference_file
    db = sqlite3.connect(tmp_path / "x")
    db.executescript("CREATE TABLE t (a); INSERT INTO t VALUES (zeroblob(50000));")
    db.close()
    data, one, two = (tmp_path / "x").read_bytes(), tmp_path / "wiki-ru.db.1", tmp_path / "wiki-ru.db.2"
    assert find(tmp_path, "ru") is None
    one.write_bytes(data[:30000])
    assert find(tmp_path, "ru") is None  # the second part is missing
    two.write_bytes(data[30000:-1])
    assert find(tmp_path, "ru") is None  # cut short
    assert one.exists()
    two.write_bytes(data[30000:])
    path = find(tmp_path, "ru")
    assert path.read_bytes() == data
    assert not one.exists() and not two.exists()
    assert find(tmp_path, "ru") == path


def test_an_unsure_draft_stops_after_its_first_sentence(bot, wiki):
    a = object.__new__(bot.Assistant)
    a.name, a.manners, a.knowledge = bot.NAME, {}, {"kk": wiki, "ru": wiki}
    written = []
    second = "Барометром."

    def generate(body, sure, stop=None):
        if "Торричелли" in body["messages"][-1]["content"]:
            yield second
            return
        for word, sureness in (("Измеряют", -9.0), (" его", 0.0), (" термометром", 0.0), (".", 0.0), (" Он", 0.0), (" ртутный.", 0.0)):
            written.append(word)
            sure.append((word, sureness))
            yield word

    a.generate = generate
    ask = [{"role": "user", "content": "Каким прибором измеряют атмосферное давление?"}]
    assert "".join(a.stream(ask)).split("\r")[-1].startswith("Барометром.\x1e") and written[-1] == "."
    second = "В отрывках нет информации об этом."
    assert "".join(a.stream(ask)).split("\r")[-1] == "Измеряют его термометром.\x1e"  # nothing found: no more of what is not known


def test_stop_ends_the_wait_for_an_engine_that_has_sent_nothing(bot):
    engine, page = socket.create_server(("127.0.0.1", 0)), socket.socketpair()
    a = object.__new__(bot.Assistant)
    a.port, stop, done = engine.getsockname()[1], bot.Stop(), threading.Event()
    watcher = threading.Thread(target=stop.watch, args=(page[0], done))
    watcher.start()
    threading.Timer(0.2, page[1].close).start()
    started = time.monotonic()
    assert list(a.generate({"max_tokens": 5}, [], stop)) == [] and stop.asked and time.monotonic() - started < 5
    watcher.join(5)
    engine.close()


@pytest.mark.parametrize(("question", "answer"), [
    ("200 минус 15%", "= 170"), ("увеличь 200 на 15%", "= 230"), ("200-ді 15 пайызға кеміт", "= 170"), ("1 000 * 5", "= 5000"), ("25 000 - 7 500", "= 17500"),
    ("сумма 1 500 и 2 500", "= 4000"), ("среднее 100 200 300", "= 200"), ("2 в степени 10", "= 1024"), ("7 в квадрате", "= 49"), ("12 санының квадраты", "= 144"),
    ("5!", "= 120"), ("остаток от деления 17 на 5", "= 2"), ("что больше 9.11 или 9.9?", "9.9 > 9.11"), ("9,11 әлде 9,9 қайсысы үлкен?", "9,9 > 9,11"),
    ("2(3+4)", "= 14"), ("7 плюс 8 минус 3", "= 12"), ("сумма чисел от 1 до 100", "= 5050"), ("5 пен 7 сандарының қосындысы", "= 12"),
    ("Реши уравнение 2x+3=7", "2x = 4\nx = 2"), ("х² − 5х + 6 = 0", "x₁ = 2; x₂ = 3"), ("x^2+1=0", "x ∈ ∅"), ("теңдеуді шеш: 5x-10=0", "x = 2"),
])  # fmt: skip
def test_more_that_is_computed(question, answer):
    assert load("arithmetic").calculation(question).endswith(answer)


@pytest.mark.parametrize("question", [
    "10:30", "8-800-555-35-35", "2024-12-28", "на сколько 9 больше 5", "сумма квадратов 3 и 4", "сумма цифр 12 и 13", "x+y=3", "1/x=2", "x^3=8", "E=mc^2",
    "(" * 290, "мне 5!", "10000 рублей плюс 5%",
])  # fmt: skip
def test_what_is_left_to_the_model(question):
    assert load("arithmetic").calculation(question) == ""
    assert "≈" in load("arithmetic").calculation("√1000000000000000000000001")


def test_short_everyday_words_tell_the_language():
    p = load("prompt")
    assert [p.answer_language(q) for q in ("Дай рецепт борща", "Курс доллара", "Борщ рецепти", "Бул не", "sen kimsin", "ok")] == ["ru", "ru", "kk", "kk", "kk", "ru"]


def test_the_time_is_told_only_when_asked():
    p = load("prompt")
    now = dt.datetime(2026, 12, 28, 17, 5)
    assert "Сейчас 17:05" in p.system_prompt("Который час?", "", now) and "Қазір сағат 17:05" in p.system_prompt("Сағат неше?", "", now)
    assert p.system_prompt("Столица Франции?", "", now) == p.system_prompt("Столица Франции?", "", now.date())
    assert not p.wants_reference("Расскажи о себе") and not p.wants_reference("Сағат неше болды?")
    assert p.wants_long("Напиши сочинение про весну") and not p.wants_long("Столица Франции?")


def test_a_plain_calculation_is_answered_without_the_model(bot):
    a = object.__new__(bot.Assistant)
    a.name, a.manners, a.knowledge = bot.NAME, {}, {}
    a.generate = lambda *_: (x for x in ["the model"])
    say = lambda q: "".join(a.stream([{"role": "user", "content": q}]))  # noqa: E731
    assert say("18 711 + 75 706") == "18\u00a0711 + 75\u00a0706 = 94\u00a0417" and say("200 минус 15%") == "200 − 15% = 170"
    assert say("12 мен 18-дің ең үлкен ортақ бөлгіші") == "ЕҮОБ (12; 18) = 6" and say("Сумма чисел 5 и 7") == "Сумма (5; 7) = 12"
    assert say("1/30000") == "1 ÷ 30\u00a0000 ≈ 0,00003333"
    assert say("Реши уравнение 2x+3=7") == "2x + 3 = 7\n2x = 4\nx = 2" and say("Привет") == "the model"


def test_the_regions_of_kazakhstan_are_those_of_today():
    p = load("prompt")
    assert "17 облыс" in p.system_prompt("Қазақстанда неше облыс бар?") and "17 областей" in p.system_prompt("А сколько там областей?", "Расскажи про Казахстан")
    assert "17" not in p.system_prompt("В какой области науки работал Эйнштейн?")
