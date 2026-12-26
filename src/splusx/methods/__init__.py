"""Typed API method objects (Command Pattern)."""

from __future__ import annotations

from splusx.methods.base import BaseMethod
from splusx.methods.bot import (
    Close,
    DeleteMyCommands,
    GetMe,
    GetMyCommands,
    LogOut,
    SetMyCommands,
)
from splusx.methods.callbacks import AnswerCallbackQuery
from splusx.methods.media import (
    GetFile,
    SendAnimation,
    SendAudio,
    SendContact,
    SendDocument,
    SendLocation,
    SendMediaGroup,
    SendPhoto,
    SendSticker,
    SendVideo,
    SendVideoNote,
    SendVoice,
)
from splusx.methods.messages import (
    CopyMessage,
    DeleteMessage,
    EditMessageCaption,
    EditMessageMedia,
    EditMessageReplyMarkup,
    EditMessageText,
    ForwardMessage,
    SendMessage,
)
from splusx.methods.updates import (
    DeleteWebhook,
    GetUpdates,
    GetWebhookInfo,
    SetWebhook,
)

__all__ = [
    "AnswerCallbackQuery",
    "BaseMethod",
    "Close",
    "CopyMessage",
    "DeleteMessage",
    "DeleteMyCommands",
    "DeleteWebhook",
    "EditMessageCaption",
    "EditMessageMedia",
    "EditMessageReplyMarkup",
    "EditMessageText",
    "ForwardMessage",
    "GetFile",
    "GetMe",
    "GetMyCommands",
    "GetUpdates",
    "GetWebhookInfo",
    "LogOut",
    "SendAnimation",
    "SendAudio",
    "SendContact",
    "SendDocument",
    "SendLocation",
    "SendMediaGroup",
    "SendMessage",
    "SendPhoto",
    "SendSticker",
    "SendVideo",
    "SendVideoNote",
    "SendVoice",
    "SetMyCommands",
    "SetWebhook",
]
