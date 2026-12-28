"""Exact answers to what a program computes better than a language model: expressions, percentages, powers, roots, equations, series, comparison."""

from __future__ import annotations

import contextlib
import math
import re
import statistics
from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction

N = r"(\d+(?:[.,]\d+)?)"
SUMS = (  # one operation on two numbers, in words
    ("×", rf"{N}\s*(?:умножить|умножь|помножить) на\s*{N}", rf"{N}-\w+ {N}-\w+ көбейт"),
    ("+", rf"{N}\s*(?:плюс|қосу)\s*{N}", rf"{N}-\w+ {N}-\w+ қос(?:са|у)"),
    ("−", rf"{N}\s*(?:минус|азайту)\s*{N}", rf"{N}-\w+ {N}-\w+ (?:алса|азайт)"),
    ("÷", rf"{N}\s*(?:разделить|раздели|поделить) на\s*{N}", rf"{N}-\w+ {N}-\w+ бөл(?:се|у)"),
)
MORE = ("+", rf"(?:увелич\w*|прибав\w*|повыс\w*)\s+{N}\s+на\s+{N}\s*(?:%|процент\w*)", rf"{N}(?:-?[а-яәғқңөұүһі]+)?\s+{N}\s*(?:%|пайыз\w*)\s*(?:-?[а-яәғқңөұүһі]+)?\s*(?:арттыр|көбейт|өсір)\w*")
LESS = ("−", rf"(?:уменьш\w*|сниз\w*|сократ\w*)\s+{N}\s+на\s+{N}\s*(?:%|процент\w*)", rf"{N}(?:-?[а-яәғқңөұүһі]+)?\s+{N}\s*(?:%|пайыз\w*)\s*(?:-?[а-яәғқңөұүһі]+)?\s*(?:кеміт|азайт|төмендет)\w*")
PERCENT = (rf"{N}\s*(?:%|процент\w*)\s+(?:от|из)\s+(?:числа\s+)?{N}(?![\d,.]*\s*%)", rf"{N}(?:-?[а-яәғқңөұүһі]+)?\s+(?:санының\s+)?{N}\s*(?:%|пайыз|процент)")
ROOT = (rf"(?:корень (?:квадратный )?из|квадратный корень из|√)\s*(?:числа\s+)?\(?{N}\)?", rf"{N}(?:-?[а-яәғқңөұүһі]+)?\s+(?:санының\s+)?(?:квадрат )?түбірі")

POWERS = (  # what the words say, written as an expression
    (rf"{N}\s+в\s+степени\s+(\d+)", r"\1^\2"),
    (rf"{N}\s+в\s+(\d+)(?:-?[а-я]{{1,2}})?\s+степени", r"\1^\2"),
    (rf"{N}(?:-?[а-яәғқңөұүһі]+)?\s+(?:санының\s+)?(\d+)(?:-?[а-яәғқңөұүһі]+)?\s+дәрежесі\w*", r"\1^\2"),
    (rf"{N}\s+в\s+квадрате|квадрат\s+(?:числа\s+)?{N}|{N}(?:-?[а-яәғқңөұүһі]+)?\s+(?:санының\s+)?квадраты", r"\1\2\3^2"),
    (rf"{N}\s+в\s+кубе|\bкуб\s+(?:числа\s+)?{N}|{N}(?:-?[а-яәғқңөұүһі]+)?\s+(?:санының\s+)?кубы", r"\1\2\3^3"),
)
OPERATIONS = (("+", r"плюс|қосу"), ("-", r"минус|азайту"), ("*", r"(?:умножить|умножь|помножить) на|көбейту"), ("/", r"(?:раз|по)?делить на|раздели на|бөлу"))
FACTORIAL = (r"(\d+)\s*!", r"факториал\s+(?:числа\s+)?(\d+)", r"(\d+)(?:-?[а-яәғқңөұүһі]+)?\s+(?:санының\s+)?факториал\w*")
REMAINDER = (r"остаток\s+(?:от|при)\s+делени[ия]\s+(?:числа\s+)?(\d+)\s+на\s+(\d+)", r"(\d+)-?[а-яәғқңөұүһі]+\s+(\d+)-?[а-яәғқңөұүһі]+\s+бөлген\w*\s+қалды\w+")
UP_TO = (r"сумм\w*\s+(?:всех\s+)?(?:натуральных\s+|целых\s+)?(?:чисел\s+)?от\s+(\d+)\s+до\s+(\d+)", r"(\d+)-?[а-яәғқңөұүһі]+\s+(\d+)-?[а-яәғқңөұүһі]+\s+дейінгі\s+(?:барлық\s+)?(?:натурал\s+)?сандар\w*\s+қосынды\w+")
CLOCK_OR_PHONE = re.compile(r"\d{1,2}:\d\d(?::\d\d)?|\+?\d+(?:-\d+){3,}|\d{4}-\d\d?-\d\d?|\d\d?-\d\d?-\d{4}")


def only_mode(values: list[Fraction]) -> Fraction:
    """ValueError when several numbers are equally frequent."""
    found = statistics.multimode(values)
    if len(found) != 1:
        raise ValueError(values)
    return found[0]


def two(values: list[Fraction], do: Callable[[Fraction, Fraction], Fraction]) -> Fraction:
    if len(values) != 2:
        raise ValueError(values)
    return do(*values)


SERIES = (  # sign, words, function; only for a question that lists the numbers
    ("НОД", r"\bнод\b|наибольш\w+ общ\w+ делител|ең үлкен ортақ бөлгіш|\bеүоб\b", lambda v: Fraction(math.gcd(*v))),
    ("НОК", r"\bнок\b|наименьш\w+ общ\w+ кратн|ең кіші ортақ еселі|\bекое\b", lambda v: Fraction(math.lcm(*v))),
    ("медиана", r"медиан", statistics.median),
    ("мода", r"\bмод[аеуы]\w*", lambda v: only_mode(v)),
    ("размах", r"размах|(?:қатардың|сандардың) (?:құлаш\w*|өзгеріс ауқым\w*)", lambda v: max(v) - min(v)),
    ("среднее", r"средн\w+ арифметическ|средн\w+ (?:значени|чис)|\bсреднее\b|арифметикалық орта", lambda v: sum(v, Fraction()) / len(v)),
    ("сумма", r"\bсумм\w*|қосынды", lambda v: sum(v, Fraction())),
    ("произведение", r"\bпроизведени\w*|көбейтінді", lambda v: math.prod(v, start=Fraction(1))),
    ("разность", r"\bразност\w*|айырма(?!шыл)", lambda v: two(v, lambda a, b: a - b)),
    ("частное", r"\bчастное\b|бөлінді", lambda v: two(v, lambda a, b: a / b)),
)
ASKS = re.compile(r"сколько будет|чему рав\w+|вычисли\w*|посчитай\w*|найди\w*|значение|выражени\w*|неше(?: болады)?|нешеге тең|есепте\w*|қанша|болады|мәнін|та[бп]\w*|өрнек\w*|тең|[?=:.\s]")
PLAIN = re.compile(  # words that do not change what is asked; any other word leaves the question to the model
    r"чис\w+|числов\w+|ряд\w*|определите|определи|найдите|найди|назови\w*|вычисли\w*|посчитай\w*|каков\w*|чему|равен|равна|равно|сколько|будет|это|и|для|от|из|"
    r"сан\w*|қатар\w*|мен|бен|пен|және|та[бп]\w*|анықта\w*|есепте\w*|неше\w*|нешеге|қанша|қандай|болады|тең|нің|ның|тің|тың|дің|дың|ні|ны|ті|ты|ді|ды|і|ы|ін|ын|ін\w*|квадратный",
)
COMPARE = r"(?:что|какое|какой|которое|из|чисел|числ\w+|сан\w*|или|либо|әлде|немесе|қайсы\w*|м[аеы]|б[ае]|п[ае]|больше|меньше|үлкен\w*|кіші\w*|артық|кем)"
SOLVE = re.compile(r"реши\w*|решени\w*|уравнени\w*|найди\w*|корн\w+|корень|чему|рав\w+|вычисли\w*|теңдеу\w*|шеш\w*|та[бп]\w*|түбір\w*|неше\w*|тең")
TOKEN = re.compile(r"\d+(?:[.,]\d+)?|\*\*|[-+*/^()]")


def nothing_else(text: str, pattern: str) -> bool:
    return all(PLAIN.fullmatch(w) for w in re.findall("[a-zа-яёәғқңөұүһі]+", re.sub(pattern + r"[а-яәғқңөұүһі]*", " ", text, count=1)))


def number(text: str) -> Fraction:
    return Fraction(text.replace(",", "."))


def shown(value: Fraction) -> tuple[str, str]:
    """"=" or "≈" and the number: in full when it ends within ten decimals, else with four."""
    places = 4
    if round(value, 10) == value:
        places = 10
    elif 0 < abs(value) < Fraction(1, 100):  # four digits that count, not "0"
        places = min(4 + len(str(int(1 / abs(value)))) - 1, 40)
    short = round(value, places)
    text = str(short.numerator) if short.denominator == 1 else f"{Decimal(short.numerator) / short.denominator:.{places}f}".rstrip("0").replace(".", ",")
    return "=" if short == value else "≈", text.replace("-", "−")


def evaluate(text: str) -> Fraction:
    """+ − × ÷ ^ and brackets with the usual precedence; ValueError for anything else."""
    tokens = TOKEN.findall(text)
    if "".join(tokens) != re.sub(r"\s", "", text):
        raise ValueError(text)

    def take() -> str:
        if not tokens:
            raise ValueError(text)
        return tokens.pop(0)

    def atom() -> Fraction:
        token = take()
        if token == "-":
            return -power()
        if token == "(":
            value = total()
            if take() != ")":
                raise ValueError(text)
            return value
        return number(token)  # ValueError for an operator out of place

    def power() -> Fraction:
        value = atom()
        if tokens and tokens[0] in ("^", "**"):
            take()
            exponent = power()
            if exponent.denominator != 1 or abs(exponent) > 64 or abs(value) > 10**6:
                raise ValueError(text)
            value **= int(exponent)
        return value

    def product() -> Fraction:
        value = power()
        while tokens and tokens[0] in "*/":
            value = value * power() if take() == "*" else value / power()
        return value

    def total() -> Fraction:
        value = product()
        while tokens and tokens[0] in "+-":
            value = value + product() if take() == "+" else value - product()
        return value

    result = total()
    if tokens:
        raise ValueError(text)
    return result


def joined(text: str) -> str:
    """"1 000 000" is one number."""
    return re.sub(r"(?<![\d.,])\d{1,3}(?: \d{3})+(?!\d)", lambda m: m[0].replace(" ", ""), text)


def expression(text: str) -> str:
    """The question with its words taken away, when only an expression with an operation is left."""
    text = joined(text)
    for pattern, written in POWERS:
        text = re.sub(pattern, written, text)
    for sign, word in OPERATIONS:
        text = re.sub(rf"(?<=\d)\s*(?:{word})\s*(?=\d)", sign, text)
    text = re.sub(r"(?<=[\d)])\s*[xх]\s*(?=[\d(])", "*", text)
    text = text.translate(str.maketrans({"×": "*", "·": "*", "÷": "/", "−": "-", "–": "-"}))
    text = re.sub(r"(?<=[\d)])\s*:\s*(?=[\d(])", "/", text)
    text = re.sub(r"(?<!\d)[.]|[.](?!\d)", " ", text)
    text = re.sub(ASKS.pattern.replace(r".\s]", r"]"), " ", text).strip(" ,")
    text = re.sub(r"(?<=[\d)])\s*(?=\()", "*", text)
    return text if re.search(r"[\d)]\s*(?:[-+/^]|\*\*?)\s*[-(\d]", text) and not re.search(r"\d\s+\d", text) else ""


def pretty(written: str) -> str:
    text = re.sub(r"\s*([-+*/=])\s*", r" \1 ", written.replace("**", "^")).strip()
    text = re.sub(r"(^|[(^]|[-+*/=] ) ?- ", r"\1-", text)  # a sign and not an operation
    return text.replace("*", "×").replace("/", "÷").replace("-", "−")


def equation(text: str) -> str:
    """A linear or quadratic equation in one unknown: the lines of its solution, or ""."""
    text = re.sub(r"\s+", " ", SOLVE.sub(" ", joined(text)).translate(str.maketrans({"×": "*", "·": "*", "÷": "/", "−": "-", "–": "-", "х": "x", "у": "y", "²": "^2"}))).strip(" .,:;?!")
    if text.count("=") != 1 or not re.fullmatch(r"[-+*/^()=\d.,\sxyz]+", text) or len(found := set(re.findall("[xyz]", text))) != 1:
        return ""
    name = found.pop()
    sides = [re.sub(rf"(?<=[\d)])\s*(?=[{name}(])|(?<={name})\s*(?=\()", "*", s) for s in text.split("=")]
    values = [evaluate(sides[0].replace(name, f"({n})")) - evaluate(sides[1].replace(name, f"({n})")) for n in range(1, 8)]
    second = {values[i + 2] - 2 * values[i + 1] + values[i] for i in range(5)}
    if len(second) != 1:  # not a polynomial of degree two or less
        return ""
    a = second.pop() / 2
    b = values[1] - values[0] - 3 * a
    c = values[0] - a - b
    head = re.sub(r"\^2(?!\d)", "²", pretty(text))
    whole = all(shown(k)[0] == "=" for k in (a, b, c))  # a line with a rounded coefficient would not be true
    if not a:
        if not b:
            return ""
        equal, value = shown(-c / b)
        lines = [head, f"{times(b, name)} = {shown(-c)[1]}" if whole else head, f"{name} {equal} {value}"]
        return "\n".join(dict.fromkeys(lines))
    square = b * b - 4 * a * c
    normal = times(a, name + "²") + "".join(f" {'+' if k > 0 else '−'} {times(abs(k), x)}" for k, x in ((b, name), (c, "")) if k) + " = 0"
    steps = list(dict.fromkeys([head, normal if whole else head]))
    if square < 0:
        return "\n".join([*steps, f"D = {shown(square)[1]} < 0, {name} ∈ ∅"])
    root = exact_root(square)
    roots = sorted({(-b - root) / (2 * a), (-b + root) / (2 * a)})
    found = [f"{name}{'₁₂'[i] if len(roots) == 2 else ''} {equal} {value}" for i, (equal, value) in enumerate(map(shown, roots))]
    return "\n".join([*steps, f"D {shown(square)[0]} {shown(square)[1]}", "; ".join(found)])


def times(k: Fraction, x: str) -> str:
    """"3x", "x", "−x", or the number alone."""
    sign, size = "−" if k < 0 else "", shown(abs(k))[1]
    return sign + (x if x and size == "1" else size + x)


def exact_root(x: Fraction) -> Fraction:
    """Exact when there is an exact root, else to twenty places, which are never taken for an exact answer."""
    top, bottom = math.isqrt(x.numerator), math.isqrt(x.denominator)
    if top * top == x.numerator and bottom * bottom == x.denominator:
        return Fraction(top, bottom)
    return Fraction(math.isqrt(x.numerator * x.denominator * 10**40), x.denominator * 10**20)


def calculation(question: str) -> str:
    """"347 × 286 = 99242", or "" when the question is not a plain calculation."""
    try:
        return compute(question.lower().replace("\xa0", " ").strip()) if len(question) <= 300 else ""
    except (ValueError, ArithmeticError, RecursionError):
        return ""


IN_KAZAKH = {"НОД": "ЕҮОБ", "НОК": "ЕКОЕ", "среднее": "Арифметикалық орта", "сумма": "Қосынды", "произведение": "Көбейтінді", "разность": "Айырма", "частное": "Бөлінді",
             "размах": "Құлаш", "остаток": "қалдық"}  # fmt: skip


def exact_answer(question: str, kk: bool) -> str:
    """The calculation as an answer by itself: nothing is left for the model to add, or to copy wrongly."""
    found = calculation(question).replace("остаток (қалдық)", "остаток")
    if kk:
        found = re.sub("|".join(IN_KAZAKH), lambda m: IN_KAZAKH[m[0]], found)
    found = re.sub(r"(?<![\d,.])\d{5,}", lambda m: f"{int(m[0]):,}".replace(",", "\u00a0"), found)
    found = re.sub(r", [xyz] ∈ ∅", ": нақты түбірі жоқ" if kk else ": действительных корней нет", found)
    return found if re.match("[xyz]", found) else found[:1].upper() + found[1:]


def compute(text: str) -> str:
    if CLOCK_OR_PHONE.fullmatch(text.strip(" ?.!")):
        return ""
    if "=" in text and re.search("[xyzху]", text) and (solved := equation(text)):
        return solved
    if (written := expression(text)) and not re.fullmatch(r"\d{4}\s*-\s*\d{4}", written):
        with contextlib.suppress(ValueError):
            sign, value = shown(evaluate(written))
            return f"{pretty(written)} {sign} {value}"
    whole = joined(text)
    if m := re.fullmatch(rf"(?:сколько будет\s*)?{N}\s*([-+−–]|плюс|минус)\s*{N}\s*(?:%|процент\w*|пайыз)[\s?=.]*", whole):
        return changed(m[1], "+" if m[2] in ("+", "плюс") else "−", m[3])
    found = re.findall(r"(?<![\d,.])-?\d+(?:[.,]\d+)?", whole)
    if len(found) == 2:
        for sign, *patterns in (MORE, LESS):
            for pattern in patterns:
                if (m := re.search(pattern, whole)) and nothing_else(whole, pattern):
                    return changed(m[1], sign, m[2])
        for sign, *patterns in SUMS:
            for pattern in patterns:
                if (m := re.search(pattern, whole)) and not re.match(r"\s*(?:%|процент|пайыз)", whole[m.end() :]):
                    a, b = number(m[1]), number(m[2])
                    equal, value = shown({"×": lambda: a * b, "+": lambda: a + b, "−": lambda: a - b, "÷": lambda: a / b}[sign]())  # noqa: B023
                    return f"{m[1]} {sign} {m[2]} {equal} {value}"
        for i, pattern in enumerate(PERCENT):
            if (m := re.search(pattern, whole)) and nothing_else(whole, pattern):
                part, base = (m[1], m[2]) if i == 0 else (m[2], m[1])
                equal, value = shown(number(part) * number(base) / 100)
                return f"{base} × {part}% {equal} {value}"
        for pattern in REMAINDER:
            if (m := re.search(pattern, whole)) and nothing_else(whole, pattern):
                return f"{m[1]} = {m[2]} × {int(m[1]) // int(m[2])} + {int(m[1]) % int(m[2])}; остаток (қалдық) = {int(m[1]) % int(m[2])}"
        for pattern in UP_TO:
            if (m := re.search(pattern, whole)) and nothing_else(whole, pattern) and (first := int(m[1])) < (last := int(m[2])):
                return f"{first} + … + {last} = {(first + last) * (last - first + 1) // 2}"
    if len(found) == 1:
        for pattern in ROOT:
            if (m := re.search(pattern, whole)) and nothing_else(whole, pattern):
                equal, value = shown(exact_root(number(m[1])))
                return f"√{m[1]} {equal} {value}"
        for pattern in FACTORIAL:
            if (m := re.search(pattern, whole)) and nothing_else(whole, pattern) and int(m[1]) <= 50:
                return f"{m[1]}! = {math.factorial(int(m[1]))}"
    if len(found) == 2 and (asked := re.search(r"(больше|үлкен|артық)|(меньше|кіші|кем)", text)) and all(re.fullmatch(COMPARE, w) for w in re.findall("[a-zа-яёәғқңөұүһі]+", text)):
        a, b = sorted(found, key=number, reverse=bool(asked[1]))
        return f"{a} {'=' if number(a) == number(b) else '>' if asked[1] else '<'} {b}"
    return series(text)


def changed(base: str, sign: str, part: str) -> str:
    """"200 − 15%" is 200 without its 15 percent."""
    share = number(part) / 100
    equal, value = shown(number(base) * (1 + share if sign == "+" else 1 - share))
    return f"{base} {sign} {part}% {equal} {value}"


def series(text: str) -> str:
    if len(re.findall(r"\d+(?:[.,]\d+)?", whole := joined(text))) > 1:  # "1 500 и 2 500", but "100 200 300" are three numbers
        text = whole
    found = re.findall(r"(?<![\d,.])-?\d+(?:[.,]\d+)?", text)
    listed = re.findall(r"(?<![\w·*/^])-?\d+(?:,\d+)?(?![\d·*/^])", text)
    kinds = [(name, function) for name, pattern, function in SERIES if re.search(pattern, text) and nothing_else(text, f"(?:{pattern})")]
    if len(kinds) != 1 or not 2 <= len(listed) == len(found):
        return ""
    name, function = kinds[0]
    values = [number(x) for x in listed]
    if name in ("НОД", "НОК"):
        if any(v.denominator != 1 or v <= 0 for v in values):
            return ""
        values = [int(v) for v in values]  # type: ignore[misc]
    equal, value = shown(Fraction(function(values)))
    return f"{name} ({'; '.join(listed)}) {equal} {value}"
