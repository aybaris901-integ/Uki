"""P1 · two versions of the assistant on the same questions, asked through its own page address (docs/ml/REPORTS/P1.md).

Usage: python benchmarks/p1_exam.py --url http://127.0.0.1:8765 --set sums --out x.jsonl
Sets: `sums` (made here from random numbers, the answer is computed), `chat` (C1 DEV + FINAL + CHECK), `facts` (KazMMLU,
CC-BY-NC-4.0, texts stay out of git; needs --mmlu).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmarks.c1_chat_base import CHECK, DEV, FINAL, correct  # noqa: E402

PER_KIND = 2


def sums(seed: int) -> list[dict[str, Any]]:
    """Everyday sums as people type them; the gold answer is computed here and not by the assistant's own calculator."""
    rng, out = random.Random(seed), []
    space = lambda n: f"{n:,}".replace(",", " ")  # noqa: E731
    for _ in range(PER_KIND):
        a, b, p = rng.randint(1100, 98000), rng.randint(1100, 98000), rng.choice([5, 12, 15, 20, 35])
        base, n, m, k = 100 * rng.randint(3, 90), rng.randint(13, 39), rng.randint(3, 9), rng.randint(6, 11)
        x, y, c = rng.randint(2, 12), rng.randint(-9, -2), rng.randint(3, 9)
        big, end, low = rng.randint(200, 900), 10 * rng.randint(5, 20), rng.randint(2, 8)
        out += [
            (f"{space(a)} + {space(b)}", a + b), (f"Сколько будет {space(a + b)} - {space(b)}?", a), (f"{space(a)} * {m}", a * m),
            (f"{base} минус {p}%", base * (100 - p) / 100), (f"Увеличь {base} на {p}%", base * (100 + p) / 100),
            (f"{base}-ді {p} пайызға кеміт", base * (100 - p) / 100), (f"{p}% от {base}", base * p / 100), (f"{base} санының {p} пайызы", base * p / 100),
            (f"2 в степени {k}", 2**k), (f"{n} в квадрате", n * n), (f"{n} санының квадраты", n * n), (f"{m}!", math.factorial(m)),
            (f"Остаток от деления {big} на {n}", big % n), (f"Сумма чисел от 1 до {end}", end * (end + 1) // 2), (f"{big} пен {n} сандарының айырмасы", big - n),
            (f"Произведение чисел {n} и {k}", n * k), (f"Что больше: {m}.{low}1 или {m}.{low + 1}?", f"{m}.{low + 1}"), (f"{m},{low + 1} әлде {m},{low}1 қайсысы үлкен?", f"{m},{low + 1}"),
            (f"Реши уравнение: {c}x + {n} = {c * x + n}", x), (f"Теңдеуді шеш: {m}x - {k} = {m * y - k}", y),
        ]  # fmt: skip
    return [{"id": f"sum-{i}", "q": q, "gold": g} for i, (q, g) in enumerate(out)]


def has(answer: str, gold: Any) -> bool:
    """The number asked for is the last one of the answer, or the answer is that number in bold or after "="; for "which is more" it comes first."""
    text = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", answer).replace("−", "-").replace("–", "-")
    numbers = [float(x.replace(",", ".")) for x in re.findall(r"(?<![\w.,])-?\d+(?:[.,]\d+)?", text)]
    if not numbers:
        return False
    if isinstance(gold, str):
        return numbers[0] == float(gold.replace(",", "."))
    return abs(numbers[-1] - gold) < 1e-6 or re.search(rf"(?:=|—|:|тең|равн\w+|будет)\s*\**{re.escape(f'{gold:g}'.replace('.', ','))}(?![\d,])", text) is not None


def ask(url: str, question: str) -> dict[str, Any]:
    body = json.dumps({"messages": [{"role": "user", "content": question}]}).encode()
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(url + "/chat", body, {"Content-Type": "application/json"}), timeout=600) as r:
        first = r.read(1)
        started = time.time() - t
        text = (first + r.read()).decode().split("\r")[-1]
    answer, _, note = text.partition("\x1e")
    return {"a": answer, "note": note, "checked": "\x1e" in text, "first_s": round(started, 2), "s": round(time.time() - t, 2)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8765")
    ap.add_argument("--set", choices=("sums", "chat", "facts"), required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--mmlu", type=Path)
    ap.add_argument("--ids", type=Path, help="facts: the ids to ask, one per line")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if a.set == "sums":
        rows = sums(a.seed)
    elif a.set == "chat":
        rows = [{"id": f"chat-{i}", "q": q, "ok": ok} for i, (q, ok) in enumerate([*DEV, *FINAL, *CHECK])]
    else:
        from benchmarks.f2_exam import facts, pick, questions

        ids = a.ids.read_text().split()
        rows = [r for half in ("dev", "test") for r in [*facts(a.mmlu, half, 10**6, frozenset()), *pick(questions(a.mmlu), half, 10**6, frozenset())]]
        rows = [r for r in rows if r["id"] in ids]
    done = {json.loads(x)["id"] for x in a.out.read_text(encoding="utf-8").splitlines()} if a.out.exists() else set()
    with a.out.open("a", encoding="utf-8") as f:
        for r in rows:
            if r["id"] in done:
                continue
            got = ask(a.url, str(r["q"]))
            if a.set == "sums":
                good = has(got["a"], r["gold"])
            elif a.set == "chat":
                good = correct(r["q"], got["a"], r["ok"])
            else:
                from benchmarks import f1_exam
                from benchmarks.f2_exam import right

                good = right(str(r["gold"]), got["a"]) if "gold" in r else f1_exam.right(r, got["a"])
            f.write(json.dumps({"id": r["id"], "right": bool(good), **got, "q": r["q"]}, ensure_ascii=False) + "\n")
            f.flush()
    out = [json.loads(x) for x in a.out.read_text(encoding="utf-8").splitlines()]
    print(a.out.name, "right", sum(r["right"] for r in out), "of", len(out), "seconds", round(sum(r["s"] for r in out)), "checked", sum(r["checked"] for r in out))


if __name__ == "__main__":
    main()
