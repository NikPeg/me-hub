from collections.abc import Sequence
from datetime import date, timedelta
from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from me_hub.bot import texts
from me_hub.bot.formatting import format_day_button
from me_hub.core.models import Habit, HabitKind

DAY_PICKER_DAYS = 7


class ToggleCheck(CallbackData, prefix="chk"):
    habit_id: int
    day: str
    kind: HabitKind | None = None


class SetHabitKind(CallbackData, prefix="kind"):
    habit_id: int
    kind: HabitKind
    in_list: bool


class PickDay(CallbackData, prefix="day"):
    day: str


class HabitActionKind(StrEnum):
    RENAME = "rename"
    COLOR = "color"
    ARCHIVE = "archive"
    CONFIRM_ARCHIVE = "confirm"
    DELETE = "delete"
    CONFIRM_DELETE = "confirm_delete"
    BACK = "back"


class HabitAction(CallbackData, prefix="hab"):
    action: HabitActionKind
    habit_id: int


def site_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=texts.SITE_BUTTON, url=texts.SITE_URL)]]
    )


def checkin_markup(
    habits: Sequence[Habit], done_ids: set[int], day: date, kind: HabitKind | None = None
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for habit in habits:
        mark = "✅" if habit.id in done_ids else "⬜️"
        builder.button(
            text=f"{mark} {habit.name}",
            callback_data=ToggleCheck(habit_id=habit.id, day=day.isoformat(), kind=kind),
        )
    builder.adjust(1)
    return builder.as_markup()


def day_picker_markup(today: date) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for offset in range(DAY_PICKER_DAYS):
        day = today - timedelta(days=offset)
        builder.button(
            text=format_day_button(day, today), callback_data=PickDay(day=day.isoformat())
        )
    builder.adjust(2, 3)
    return builder.as_markup()


def habits_markup(habits: Sequence[Habit]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for habit in habits:
        builder.button(
            text=f"✏️ {habit.name}",
            callback_data=HabitAction(action=HabitActionKind.RENAME, habit_id=habit.id),
        )
        evening = habit.kind == HabitKind.EVENING
        builder.button(
            text=texts.KIND_ICONS[HabitKind.EVENING if evening else HabitKind.DAY],
            callback_data=SetHabitKind(
                habit_id=habit.id,
                kind=HabitKind.DAY if evening else HabitKind.EVENING,
                in_list=True,
            ),
        )
        builder.button(
            text=texts.CHANGE_COLOR_BUTTON,
            callback_data=HabitAction(action=HabitActionKind.COLOR, habit_id=habit.id),
        )
        builder.button(
            text="🗄",
            callback_data=HabitAction(action=HabitActionKind.ARCHIVE, habit_id=habit.id),
        )
        builder.button(
            text=texts.DELETE_ICON,
            callback_data=HabitAction(action=HabitActionKind.DELETE, habit_id=habit.id),
        )
    builder.adjust(5)
    return builder.as_markup()


def confirm_delete_markup(habit_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=texts.DELETE_BUTTON,
        callback_data=HabitAction(action=HabitActionKind.CONFIRM_DELETE, habit_id=habit_id),
    )
    builder.button(
        text=texts.CANCEL_DELETE_BUTTON,
        callback_data=HabitAction(action=HabitActionKind.BACK, habit_id=habit_id),
    )
    builder.adjust(1)
    return builder.as_markup()


def confirm_archive_markup(habit_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=texts.ARCHIVE_BUTTON,
        callback_data=HabitAction(action=HabitActionKind.CONFIRM_ARCHIVE, habit_id=habit_id),
    )
    builder.button(
        text=texts.BACK_BUTTON,
        callback_data=HabitAction(action=HabitActionKind.BACK, habit_id=habit_id),
    )
    builder.adjust(2)
    return builder.as_markup()


def habit_kind_markup(habit: Habit) -> InlineKeyboardMarkup:
    """Choice shown right after adding a habit; the current kind is checked."""
    builder = InlineKeyboardBuilder()
    for kind in HabitKind:
        mark = "✅ " if habit.kind == kind else ""
        builder.button(
            text=f"{mark}{texts.KIND_BUTTONS[kind]}",
            callback_data=SetHabitKind(habit_id=habit.id, kind=kind, in_list=False),
        )
    builder.adjust(1)
    return builder.as_markup()
