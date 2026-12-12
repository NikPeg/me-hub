from html import escape

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from me_hub.bot import texts
from me_hub.bot.keyboards import (
    HabitAction,
    HabitActionKind,
    SetHabitKind,
    confirm_archive_markup,
    confirm_delete_markup,
    habit_kind_markup,
)
from me_hub.bot.messaging import show_in_place
from me_hub.bot.views import View, habits_view
from me_hub.core.habits import (
    DuplicateHabitError,
    HabitNotFoundError,
    add_habit,
    archive_habit,
    change_habit_color,
    delete_habit,
    get_active_habit,
    get_habit,
    rename_habit,
    set_habit_kind,
)
from me_hub.core.models import HABIT_NAME_MAX_LENGTH, User

router = Router(name="habits")

PLAIN_TEXT = F.text & ~F.text.startswith("/")


class HabitForm(StatesGroup):
    adding = State()
    renaming = State()


BAD_HABIT_NAME = texts.BAD_HABIT_NAME.format(max_length=HABIT_NAME_MAX_LENGTH)


@router.message(Command("habits"))
async def list_habits(message: Message, session: AsyncSession, user: User) -> None:
    view = await habits_view(session, user)
    await message.answer(view.text, reply_markup=view.markup)


@router.callback_query(HabitAction.filter(F.action == HabitActionKind.DELETE))
async def ask_delete(
    callback: CallbackQuery, callback_data: HabitAction, session: AsyncSession, user: User
) -> None:
    try:
        habit = await get_habit(session, user.id, callback_data.habit_id)
    except HabitNotFoundError:
        await _habit_gone(callback, session, user)
        return
    await show_in_place(
        callback,
        View(texts.CONFIRM_DELETE.format(name=escape(habit.name)), confirm_delete_markup(habit.id)),
    )
    await callback.answer()


@router.callback_query(HabitAction.filter(F.action == HabitActionKind.CONFIRM_DELETE))
async def confirm_delete(
    callback: CallbackQuery, callback_data: HabitAction, session: AsyncSession, user: User
) -> None:
    try:
        habit = await delete_habit(session, user.id, callback_data.habit_id)
    except HabitNotFoundError:
        await _habit_gone(callback, session, user)
        return
    await session.commit()
    await callback.answer(texts.HABIT_DELETED.format(name=habit.name))
    await show_in_place(callback, await habits_view(session, user))


@router.message(Command("add"))
async def start_adding(
    message: Message, command: CommandObject, state: FSMContext, session: AsyncSession, user: User
) -> None:
    if command.args:
        await _add(message, command.args, state, session, user)
        return
    await state.set_state(HabitForm.adding)
    await message.answer(texts.ASK_HABIT_NAME)


@router.message(HabitForm.adding, PLAIN_TEXT)
async def finish_adding(
    message: Message, state: FSMContext, session: AsyncSession, user: User
) -> None:
    await _add(message, message.text or "", state, session, user)


async def _add(
    message: Message, name: str, state: FSMContext, session: AsyncSession, user: User
) -> None:
    try:
        habit = await add_habit(session, user, name)
    except DuplicateHabitError as error:
        await message.answer(texts.DUPLICATE_HABIT.format(name=escape(error.name)))
        return
    except ValueError:
        await message.answer(BAD_HABIT_NAME)
        return
    await session.commit()
    await state.clear()
    await message.answer(
        texts.HABIT_ADDED.format(name=escape(habit.name)), reply_markup=habit_kind_markup(habit)
    )


@router.callback_query(SetHabitKind.filter())
async def change_kind(
    callback: CallbackQuery, callback_data: SetHabitKind, session: AsyncSession, user: User
) -> None:
    try:
        habit = await set_habit_kind(session, user.id, callback_data.habit_id, callback_data.kind)
    except HabitNotFoundError:
        await _habit_gone(callback, session, user)
        return
    await session.commit()
    await callback.answer(
        texts.HABIT_KIND_SET.format(name=habit.name, kind=texts.KIND_NAMES[habit.kind])
    )
    if callback_data.in_list:
        view = await habits_view(session, user)
    else:
        view = View(texts.HABIT_ADDED.format(name=escape(habit.name)), habit_kind_markup(habit))
    await show_in_place(callback, view)


@router.callback_query(HabitAction.filter(F.action == HabitActionKind.RENAME))
async def start_renaming(
    callback: CallbackQuery,
    callback_data: HabitAction,
    state: FSMContext,
    session: AsyncSession,
    user: User,
) -> None:
    try:
        habit = await get_active_habit(session, user.id, callback_data.habit_id)
    except HabitNotFoundError:
        await _habit_gone(callback, session, user)
        return
    await state.set_state(HabitForm.renaming)
    await state.update_data(habit_id=habit.id)
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer(texts.ASK_NEW_HABIT_NAME.format(name=escape(habit.name)))


@router.message(HabitForm.renaming, PLAIN_TEXT)
async def finish_renaming(
    message: Message, state: FSMContext, session: AsyncSession, user: User
) -> None:
    habit_id = (await state.get_data()).get("habit_id")
    if not isinstance(habit_id, int):
        await state.clear()
        await message.answer(texts.HABIT_NOT_FOUND)
        return
    try:
        habit = await rename_habit(session, user.id, habit_id, message.text or "")
    except HabitNotFoundError:
        await state.clear()
        await message.answer(texts.HABIT_NOT_FOUND)
        return
    except DuplicateHabitError as error:
        await message.answer(texts.DUPLICATE_HABIT.format(name=escape(error.name)))
        return
    except ValueError:
        await message.answer(BAD_HABIT_NAME)
        return
    await session.commit()
    await state.clear()
    await message.answer(texts.HABIT_RENAMED.format(name=escape(habit.name)))


@router.callback_query(HabitAction.filter(F.action == HabitActionKind.ARCHIVE))
async def ask_archive(
    callback: CallbackQuery, callback_data: HabitAction, session: AsyncSession, user: User
) -> None:
    try:
        habit = await get_active_habit(session, user.id, callback_data.habit_id)
    except HabitNotFoundError:
        await _habit_gone(callback, session, user)
        return
    view = View(
        texts.CONFIRM_ARCHIVE.format(name=escape(habit.name)), confirm_archive_markup(habit.id)
    )
    await show_in_place(callback, view)
    await callback.answer()


@router.callback_query(HabitAction.filter(F.action == HabitActionKind.COLOR))
async def change_color(
    callback: CallbackQuery, callback_data: HabitAction, session: AsyncSession, user: User
) -> None:
    try:
        habit = await change_habit_color(session, user.id, callback_data.habit_id)
    except HabitNotFoundError:
        await _habit_gone(callback, session, user)
        return
    await session.commit()
    await callback.answer(texts.HABIT_COLOR_CHANGED.format(name=habit.name))
    await show_in_place(callback, await habits_view(session, user))


@router.callback_query(HabitAction.filter(F.action == HabitActionKind.CONFIRM_ARCHIVE))
async def confirm_archive(
    callback: CallbackQuery, callback_data: HabitAction, session: AsyncSession, user: User
) -> None:
    try:
        habit = await archive_habit(session, user, callback_data.habit_id)
    except HabitNotFoundError:
        await _habit_gone(callback, session, user)
        return
    await session.commit()
    await callback.answer(texts.HABIT_ARCHIVED.format(name=habit.name))
    await show_in_place(callback, await habits_view(session, user))


@router.callback_query(HabitAction.filter(F.action == HabitActionKind.BACK))
async def back_to_list(callback: CallbackQuery, session: AsyncSession, user: User) -> None:
    await show_in_place(callback, await habits_view(session, user))
    await callback.answer()


async def _habit_gone(callback: CallbackQuery, session: AsyncSession, user: User) -> None:
    await callback.answer(texts.HABIT_NOT_FOUND, show_alert=True)
    await show_in_place(callback, await habits_view(session, user))
