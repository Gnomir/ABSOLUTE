"""Зведений реєстр статусів docs/ISSUES_JOURNAL.md (ISS-103).

Записи журналу розкидані не за номером, частина має дублікати
(«архів», «історія»). Скрипт будує одну таблицю ID → статус → назва між
маркерами REGISTRY:BEGIN/END і перевіряє узгодженість:

* кожен ISS-номер має хоча б один заголовок зі статусом;
* жоден номер не має одночасно відкритого й закритого статусу
  (так ISS-037 лишався 🟡 OPEN поруч із «✅ FIXED — ISS-036 / ISS-037»);
* таблиця в журналі збігається з тим, що генерується.

    python scripts/journal_index.py          # оновити таблицю
    python scripts/journal_index.py --check  # exit 1, якщо щось не так
"""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

JOURNAL = Path(__file__).resolve().parent.parent / "docs" / "ISSUES_JOURNAL.md"
BEGIN, END = "<!-- REGISTRY:BEGIN -->", "<!-- REGISTRY:END -->"
CLOSED, OPEN, INFO = "✅ закрито", "відкрито", "ℹ️ інфо"


def _status(heading: str) -> str | None:
    h = heading.upper()
    if "(ІСТОРІЯ)" in h:
        return None  # пояснювальна частина іншого запису, не статус
    if "FIXED" in h or "CLOSED" in h:
        return CLOSED
    if "OPEN" in h:
        return OPEN
    if "INFO" in h:
        return INFO
    return None


def parse(lines: list[str]) -> dict[int, dict]:
    reg: dict[int, dict] = {}
    for i, line in enumerate(lines):
        if not line.startswith("### ") or "ISS-" not in line:
            continue
        st = _status(line)
        title, fallback = "", ""
        for nxt in lines[i + 1:i + 8]:
            if nxt.startswith("### "):
                break
            m = re.match(r"\*\*Назва:\*\*\s*(.*)", nxt)
            if m:
                title = m.group(1).strip()
                break
            if not fallback and nxt.strip() and not nxt.startswith(("---", ">")):
                fallback = re.sub(r"\*\*[^*]+:\*\*\s*", "", nxt).replace("**", "").strip()
        mark = next((e for e in ("🔴", "🟡", "🟢") if e in line), "")
        ids = list(map(int, re.findall(r"ISS-(\d+)", line)))
        # пріоритет назви: заголовок лише з цим ID > спільний > перший рядок тексту
        rank = 3 if title and len(ids) == 1 else 2 if title else 1 if fallback else 0
        for n in ids:
            e = reg.setdefault(n, {"st": set(), "title": "", "mark": "", "rank": 0})
            if st:
                e["st"].add(st)
            if st == OPEN and mark:
                e["mark"] = mark
            if rank > e["rank"]:
                e["title"], e["rank"] = title or fallback, rank
    return reg


def errors(reg: dict[int, dict]) -> list[str]:
    out = []
    for n, e in sorted(reg.items()):
        if not e["st"]:
            out.append(f"ISS-{n:03d}: немає заголовка зі статусом")
        if CLOSED in e["st"] and OPEN in e["st"]:
            out.append(f"ISS-{n:03d}: одночасно закрито й відкрито")
    missing = sorted(set(range(1, max(reg) + 1)) - set(reg))
    if missing:
        out.append("пропущені номери: " + ", ".join(f"ISS-{m:03d}" for m in missing))
    return out


def render(reg: dict[int, dict]) -> str:
    rows = []
    cnt = {CLOSED: 0, OPEN: 0, INFO: 0}
    for n, e in sorted(reg.items()):
        st = next(iter(e["st"])) if len(e["st"]) == 1 else "⚠️ суперечність"
        cnt[st] = cnt.get(st, 0) + 1
        shown = f"{e['mark']} {st}".strip() if st == OPEN else st
        title = e["title"].replace("|", "\\|")
        if len(title) > 110:
            title = title[:107] + "…"
        rows.append(f"| ISS-{n:03d} | {shown} | {title or '—'} |")
    head = (f"**Підсумок:** {len(reg)} записів — {cnt[CLOSED]} закрито, "
            f"{cnt[OPEN]} відкрито, {cnt[INFO]} інформаційних. "
            "Згенеровано `scripts/journal_index.py`; не редагувати вручну, "
            "перевірка — `python scripts/journal_index.py --check`.\n\n"
            "| ID | Статус | Назва |\n|---|---|---|")
    return "\n".join([BEGIN, head, *rows, END])


def main() -> int:
    text = io.open(JOURNAL, encoding="utf-8").read()
    if BEGIN not in text or END not in text:
        print(f"немає маркерів {BEGIN}/{END} у {JOURNAL.name}")
        return 1
    pre, rest = text.split(BEGIN, 1)
    _, post = rest.split(END, 1)
    reg = parse((pre + post).splitlines())
    errs = errors(reg)
    new = pre + render(reg) + post
    if "--check" in sys.argv:
        if new != text:
            errs.append("реєстр застарів — запустіть scripts/journal_index.py")
        for e in errs:
            print("FAIL:", e)
        print("OK" if not errs else f"{len(errs)} проблем")
        return 1 if errs else 0
    io.open(JOURNAL, "w", encoding="utf-8", newline="").write(new)
    for e in errs:
        print("FAIL:", e)
    print(f"реєстр оновлено: {len(reg)} записів")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
