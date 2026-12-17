"""🎮 Bot 3 — O'yin markazi: XO, Tosh-qaychi-qog'oz, Son topish, Tezkor matematika."""

from __future__ import annotations

import asyncio
import random
import time
from collections import Counter, defaultdict
from functools import lru_cache
from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from common import main_entry, register_basics, reply_menu, safe_edit, setup_logging

log = setup_logging("games")
router = Router()

BTN_XO = "❌⭕ XO"
BTN_RPS = "✊ Tosh-qaychi-qog'oz"
BTN_GUESS = "🔢 Son topish"
BTN_MATH = "➕ Tezkor matematika"
BTN_STATS = "🏆 Natijalar"
MENU = reply_menu([[BTN_XO, BTN_RPS], [BTN_GUESS, BTN_MATH], [BTN_STATS]])

STATS: dict[int, Counter] = defaultdict(Counter)


class GuessState(StatesGroup):
    playing = State()


class MathState(StatesGroup):
    playing = State()


register_basics(
    router,
    title="🎮 <b>O'yin markazi</b>",
    body=(
        "4 ta qiziqarli o'yin:\n\n❌⭕ <b>XO</b> — botga qarshi (3 daraja)\n"
        "✊ <b>Tosh-qaychi-qog'oz</b>\n🔢 <b>Son topish</b> — 1 dan 100 gacha\n"
        "➕ <b>Tezkor matematika</b> — vaqtga qarshi\n\nOmad! 🍀"
    ),
    help_text="📚 Menyudan o'yinni tanlang. Natijalaringiz 🏆 Natijalar bo'limida. Chiqish: /cancel",
    kb=MENU,
)


def btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


# ═════════════════════ ❌⭕ XO ═════════════════════

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
DIFFS = {"e": "🟢 Oson", "m": "🟡 O'rta", "h": "🔴 Qiyin"}


def winner(board: str) -> tuple[str | None, tuple[int, ...]]:
    for a, b, c in LINES:
        if board[a] != "-" and board[a] == board[b] == board[c]:
            return board[a], (a, b, c)
    return None, ()


@lru_cache(maxsize=None)
def minimax(board: str, turn: str) -> int:
    """'O' (bot) nuqtai nazaridan baho: +1 yutadi, 0 durang, -1 yutqazadi."""
    w, _ = winner(board)
    if w == "O":
        return 1
    if w == "X":
        return -1
    if "-" not in board:
        return 0
    nxt = "X" if turn == "O" else "O"
    scores = [minimax(board[:i] + turn + board[i + 1:], nxt) for i, c in enumerate(board) if c == "-"]
    return max(scores) if turn == "O" else min(scores)


def bot_move(board: str, diff: str) -> int:
    empty = [i for i, c in enumerate(board) if c == "-"]
    if diff == "e":
        return random.choice(empty)
    if diff == "m":
        for who in ("O", "X"):
            for i in empty:
                if winner(board[:i] + who + board[i + 1:])[0] == who:
                    return i
        return random.choice(empty)
    best, moves = -2, []
    for i in empty:
        s = minimax(board[:i] + "O" + board[i + 1:], "X")
        if s > best:
            best, moves = s, [i]
        elif s == best:
            moves.append(i)
    return random.choice(moves)


def xo_markup(board: str, diff: str, over: bool = False, locked: bool = False,
              win_cells: tuple[int, ...] = (), win_mark: str = "") -> InlineKeyboardMarkup:
    rows = []
    for r in range(3):
        row = []
        for c in range(3):
            i = r * 3 + c
            ch = board[i]
            label = win_mark if i in win_cells else {"X": "❌", "O": "⭕", "-": "⬜"}[ch]
            data = "noop" if (over or locked or ch != "-") else f"xo:{diff}:{board}:{i}"
            row.append(btn(label, data))
        rows.append(row)
    if over:
        rows.append([btn("🔁 Qayta o'ynash", f"xs:{diff}"), btn("⚙️ Daraja", "xs:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def xo_header(diff: str) -> str:
    return f"❌⭕ <b>XO</b> • daraja: {DIFFS[diff]} • Siz: ❌"


def diff_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[btn(name, f"xs:{k}") for k, name in DIFFS.items()]])


@router.message(F.text == BTN_XO)
async def xo_menu(m: Message, state: FSMContext) -> None:
    await state.clear()
    await m.answer("❌⭕ <b>XO</b>\n\nDarajani tanlang:", reply_markup=diff_kb())


@router.callback_query(F.data.startswith("xs:"))
async def xo_start(call: CallbackQuery) -> None:
    await call.answer()
    if not isinstance(call.message, Message) or not call.data:
        return
    diff = call.data.split(":", 1)[1]
    if diff == "menu":
        await safe_edit(call.message, "❌⭕ <b>XO</b>\n\nDarajani tanlang:", diff_kb())
        return
    if diff not in DIFFS:
        return
    board = "-" * 9
    await safe_edit(call.message, xo_header(diff) + "\n\nSizning navbatingiz!", xo_markup(board, diff))


@router.callback_query(F.data.startswith("xo:"))
async def xo_move(call: CallbackQuery) -> None:
    msg = call.message
    try:
        _, diff, board, idx = (call.data or "").split(":")
        i = int(idx)
        valid = (
            len(board) == 9 and set(board) <= set("XO-") and diff in DIFFS and 0 <= i < 9
            and board[i] == "-" and board.count("X") == board.count("O")
        )
    except ValueError:
        valid = False
    if not valid or not isinstance(msg, Message):
        await call.answer("Bu yurish mumkin emas", show_alert=False)
        return
    await call.answer()
    uid = call.from_user.id
    board = board[:i] + "X" + board[i + 1:]

    w, cells = winner(board)
    if w == "X":
        STATS[uid]["xo_w"] += 1
        await safe_edit(msg, xo_header(diff) + "\n\n🎉 <b>Siz yutdingiz!</b>",
                        xo_markup(board, diff, over=True, win_cells=cells, win_mark="🟩"))
        return
    if "-" not in board:
        STATS[uid]["xo_d"] += 1
        await safe_edit(msg, xo_header(diff) + "\n\n🤝 <b>Durang!</b>", xo_markup(board, diff, over=True))
        return

    await safe_edit(msg, xo_header(diff) + "\n\n🤖 <i>Bot o'ylayapti...</i>", xo_markup(board, diff, locked=True))
    await asyncio.sleep(0.6)
    j = bot_move(board, diff)
    board = board[:j] + "O" + board[j + 1:]
    w, cells = winner(board)
    if w == "O":
        STATS[uid]["xo_l"] += 1
        await safe_edit(msg, xo_header(diff) + "\n\n😎 <b>Bot yutdi!</b>",
                        xo_markup(board, diff, over=True, win_cells=cells, win_mark="🟥"))
    elif "-" not in board:
        STATS[uid]["xo_d"] += 1
        await safe_edit(msg, xo_header(diff) + "\n\n🤝 <b>Durang!</b>", xo_markup(board, diff, over=True))
    else:
        await safe_edit(msg, xo_header(diff) + "\n\nSizning navbatingiz!", xo_markup(board, diff))


# ═════════════════════ ✊ TOSH-QAYCHI-QOG'OZ ═════════════════════

RPS = {"r": ("🪨", "Tosh"), "s": ("✂️", "Qaychi"), "p": ("📄", "Qog'oz")}
BEATS = {"r": "s", "s": "p", "p": "r"}


def rps_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[btn(f"{e} {n}", f"rps:{k}") for k, (e, n) in RPS.items()]])


@router.message(F.text == BTN_RPS)
async def rps_menu(m: Message, state: FSMContext) -> None:
    await state.clear()
    await m.answer("✊ <b>Tosh-qaychi-qog'oz</b>\n\nTanlang 👇", reply_markup=rps_kb())


@router.callback_query(F.data.startswith("rps:"))
async def rps_play(call: CallbackQuery) -> None:
    await call.answer()
    if not isinstance(call.message, Message) or not call.data:
        return
    mine = call.data.split(":", 1)[1]
    if mine not in RPS:
        return
    for frame in ("🪨", "✂️", "📄"):
        await safe_edit(call.message, f"{frame} <b>Tosh... Qaychi... Qog'oz...</b>")
        await asyncio.sleep(0.45)
    bot_pick = random.choice(list(RPS))
    uid = call.from_user.id
    if mine == bot_pick:
        STATS[uid]["rps_d"] += 1
        verdict = "🤝 <b>Durang!</b>"
    elif BEATS[mine] == bot_pick:
        STATS[uid]["rps_w"] += 1
        verdict = "🎉 <b>Siz yutdingiz!</b>"
    else:
        STATS[uid]["rps_l"] += 1
        verdict = "😎 <b>Bot yutdi!</b>"
    await safe_edit(
        call.message,
        f"Siz: {RPS[mine][0]} {RPS[mine][1]}\nBot: {RPS[bot_pick][0]} {RPS[bot_pick][1]}\n\n{verdict}",
        rps_kb(),
    )


# ═════════════════════ 🔢 SON TOPISH ═════════════════════

MAX_TRIES = 7


def lives(left: int) -> str:
    return "❤️" * left + "🖤" * (MAX_TRIES - left)


@router.message(F.text == BTN_GUESS)
async def guess_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(GuessState.playing)
    await state.update_data(secret=random.randint(1, 100), left=MAX_TRIES)
    await m.answer(
        f"🔢 <b>Son topish</b>\n\nMen 1 dan 100 gacha son o'yladim.\n{MAX_TRIES} ta urinishingiz bor!\n"
        f"{lives(MAX_TRIES)}\n\nSonni yozing:"
    )


@router.message(GuessState.playing, F.text)
async def guess_try(m: Message, state: FSMContext) -> None:
    try:
        n = int((m.text or "").strip())
    except ValueError:
        await m.answer("❗ Iltimos, 1 dan 100 gacha butun son yozing.")
        return
    if not 1 <= n <= 100:
        await m.answer("❗ Son 1 dan 100 gacha bo'lishi kerak.")
        return
    data = await state.get_data()
    secret, left = int(data.get("secret", 50)), int(data.get("left", MAX_TRIES)) - 1
    uid = m.from_user.id if m.from_user else 0
    if n == secret:
        STATS[uid]["guess_w"] += 1
        await state.clear()
        await m.answer(f"🎉 <b>To'g'ri!</b> Son <b>{secret}</b> edi.\n{MAX_TRIES - left} ta urinishda topdingiz!")
        return
    if left <= 0:
        STATS[uid]["guess_l"] += 1
        await state.clear()
        await m.answer(f"😔 <b>Urinishlar tugadi.</b> Men <b>{secret}</b> sonini o'ylagandim.\nYana o'ynash: «{BTN_GUESS}»")
        return
    await state.update_data(left=left)
    diff = abs(n - secret)
    temp = "🔥 Juda yaqin!" if diff <= 5 else "🌡 Iliq" if diff <= 15 else "🧊 Sovuq"
    arrow = "⬆️ Kattaroq son" if n < secret else "⬇️ Kichikroq son"
    await m.answer(f"{arrow}\n{temp}\n\n{lives(left)}")


# ═════════════════════ ➕ TEZKOR MATEMATIKA ═════════════════════

QUESTIONS = 5


def gen_question() -> tuple[str, int]:
    op = random.choice("+-*")
    if op == "+":
        a, b = random.randint(10, 99), random.randint(10, 99)
        return f"{a} + {b}", a + b
    if op == "-":
        a, b = random.randint(20, 99), random.randint(10, 19)
        return f"{a} − {b}", a - b
    a, b = random.randint(2, 12), random.randint(2, 12)
    return f"{a} × {b}", a * b


@router.message(F.text == BTN_MATH)
async def math_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(MathState.playing)
    q, ans = gen_question()
    await state.update_data(n=1, score=0, ans=ans, t0=time.monotonic())
    await m.answer(f"➕ <b>Tezkor matematika</b>\n{QUESTIONS} ta misol, tezroq javob bering!\n\n<b>1/{QUESTIONS}:</b> <code>{q}</code> = ?")


@router.message(MathState.playing, F.text)
async def math_answer(m: Message, state: FSMContext) -> None:
    try:
        val = int((m.text or "").strip())
    except ValueError:
        await m.answer("❗ Faqat butun son yozing.")
        return
    data = await state.get_data()
    n, score, ans = int(data["n"]), int(data["score"]), int(data["ans"])
    ok = val == ans
    score += 1 if ok else 0
    feedback = "✅ To'g'ri!" if ok else f"❌ Xato. Javob: <b>{ans}</b>"
    if n >= QUESTIONS:
        elapsed = time.monotonic() - float(data["t0"])
        await state.clear()
        uid = m.from_user.id if m.from_user else 0
        st = STATS[uid]
        record = ""
        if score > st["math_best"] or (score == st["math_best"] and (st["math_time"] == 0 or elapsed < st["math_time"] / 100)):
            st["math_best"], st["math_time"] = score, int(elapsed * 100)
            record = "\n🏅 <b>Yangi rekord!</b>"
        stars = "⭐" * score + "▫️" * (QUESTIONS - score)
        await m.answer(f"{feedback}\n\n🏁 <b>Tugadi!</b>\n{stars}\nNatija: <b>{score}/{QUESTIONS}</b>\n⏱ Vaqt: <b>{elapsed:.1f}</b> soniya{record}")
        return
    q, nxt = gen_question()
    await state.update_data(n=n + 1, score=score, ans=nxt)
    await m.answer(f"{feedback}\n\n<b>{n + 1}/{QUESTIONS}:</b> <code>{q}</code> = ?")


# ═════════════════════ 🏆 NATIJALAR ═════════════════════

@router.message(F.text == BTN_STATS)
async def stats_show(m: Message, state: FSMContext) -> None:
    await state.clear()
    st = STATS[m.from_user.id if m.from_user else 0]
    best_time = f"{st['math_time'] / 100:.1f} s" if st["math_time"] else "—"
    await m.answer(
        "🏆 <b>Natijalaringiz</b>\n\n"
        f"❌⭕ <b>XO</b>: 🏅 {st['xo_w']}  🤝 {st['xo_d']}  💔 {st['xo_l']}\n"
        f"✊ <b>Tosh-qaychi-qog'oz</b>: 🏅 {st['rps_w']}  🤝 {st['rps_d']}  💔 {st['rps_l']}\n"
        f"🔢 <b>Son topish</b>: 🏅 {st['guess_w']}  💔 {st['guess_l']}\n"
        f"➕ <b>Matematika</b>: eng yaxshi {st['math_best']}/{QUESTIONS}, vaqt {escape(best_time)}\n\n"
        "<i>Natijalar bot qayta ishga tushguncha saqlanadi.</i>"
    )


@router.callback_query(F.data == "noop")
async def noop(call: CallbackQuery) -> None:
    await call.answer()


if __name__ == "__main__":
    main_entry(router, "games", [
        ("start", "Botni ishga tushirish"), ("menu", "Asosiy menyu"),
        ("help", "Yordam"), ("cancel", "O'yinni tugatish"),
    ])
