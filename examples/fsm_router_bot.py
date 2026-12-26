"""Phase 3 Full Example: Modular Router + Composable Filters + Middleware + FSM."""

from __future__ import annotations

import asyncio
import os

from splusx import (
    BotCommand,
    CallbackData,
    CallbackQuery,
    Command,
    Dispatcher,
    FSMContext,
    InlineKeyboardBuilder,
    LoggingMiddleware,
    Message,
    ParseMode,
    Router,
    SPlusBot,
    State,
    StateFilter,
    StatesGroup,
    Text,
    setup_logging,
)


class RegisterForm(StatesGroup):
    name = State()
    city = State()


form_router = Router(name="register_form")


@form_router.message(Command("cancel") & StateFilter("*"))
async def on_cancel(msg: Message, bot: SPlusBot, state: FSMContext) -> None:
    await state.clear()
    await bot.reply(msg, "عملیات لغو شد.")


@form_router.message(Command("start"))
async def on_start(msg: Message, bot: SPlusBot, state: FSMContext) -> None:
    await state.set_state(RegisterForm.name)
    await bot.reply(msg, "سلام! برای ثبت‌نام، <b>اسمت</b> رو بفرست (یا /cancel بزن):")


@form_router.message(StateFilter(RegisterForm.name) & Text() & ~Command())
async def on_name(msg: Message, bot: SPlusBot, state: FSMContext) -> None:
    await state.update_data(name=msg.text)
    await state.set_state(RegisterForm.city)
    await bot.reply(msg, "عالی! حالا <b>شهرت</b> رو بفرست:")


@form_router.message(StateFilter(RegisterForm.city) & Text() & ~Command())
async def on_city(msg: Message, bot: SPlusBot, state: FSMContext) -> None:
    data = await state.get_data()
    await state.update_data(city=msg.text)
    kb = (
        InlineKeyboardBuilder()
        .button("تایید نهایی", callback_data="reg:confirm")
        .button("شروع مجدد", callback_data="reg:restart")
        .adjust(2)
        .as_markup()
    )
    await bot.reply(
        msg,
        f"اطلاعات شما:\nنام: <b>{data['name']}</b>\nشهر: <b>{msg.text}</b>",
        reply_markup=kb,
    )


@form_router.callback(CallbackData("reg:", prefix=True))
async def on_confirm(cb: CallbackQuery, bot: SPlusBot, state: FSMContext) -> None:
    if cb.data == "reg:confirm":
        data = await state.get_data()
        await state.clear()
        await bot.answer_callback(cb, "ثبت شد!")
        if cb.message:
            await bot.edit_message_text(
                cb.message.chat.id,
                cb.message.message_id,
                f"ثبت‌نام <b>{data.get('name', '-')}</b> با موفقیت تکمیل شد.",
            )
    else:
        await state.set_state(RegisterForm.name)
        await bot.answer_callback(cb, "دوباره شروع کن")
        if cb.message:
            await bot.edit_message_text(
                cb.message.chat.id,
                cb.message.message_id,
                "اسمت رو دوباره بفرست:",
            )


async def main() -> None:
    setup_logging("INFO")
    token = os.environ.get("SPLUS_BOT_TOKEN")
    if not token:
        raise SystemExit("Set SPLUS_BOT_TOKEN environment variable first.")

    dp = Dispatcher()
    dp.middleware(LoggingMiddleware())
    dp.include_router(form_router)

    async with SPlusBot(token, default_parse_mode=ParseMode.HTML) as bot:
        await bot.set_my_commands(
            [
                BotCommand(command="start", description="شروع ثبت‌نام"),
                BotCommand(command="cancel", description="لغو عملیات فعلی"),
            ]
        )
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
