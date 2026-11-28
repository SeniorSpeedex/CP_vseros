import os
import re
import uuid
from urllib.parse import urlparse

from pytube import YouTube
import speech_recognition as sr

from aiogram import Bot, Dispatcher, types, executor


API_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not API_TOKEN:
    raise RuntimeError("Set the TELEGRAM_BOT_TOKEN environment variable.")

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)
recognizer = sr.Recognizer()

VIDEOS_DB_FILE = "fpo.txt"
BAN_LIST_FILE = "ban_list.txt"
DOWNLOAD_DIR = "downloads"


def is_supported_video_url(value):
    """Accept only YouTube URLs; do not pass arbitrary user URLs to pytube."""
    try:
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        return (
            parsed.scheme == "https"
            and (host == "youtu.be" or host == "youtube.com"
                 or host.endswith(".youtube.com") or host == "www.youtube-nocookie.com")
        )
    except (TypeError, ValueError):
        return False


@dp.message_handler(commands=["start"])
async def start_handler(message: types.Message):
    await message.reply(
        "Commands: /start. Выберите действие",
        reply_markup=types.InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    types.InlineKeyboardButton("Get video url", callback_data="1"),
                    types.InlineKeyboardButton("Data Base videos", callback_data="2"),
                    types.InlineKeyboardButton("Ban list", callback_data="3"),
                ]
            ]
        ),
    )


@dp.callback_query_handler(lambda query: query.data in ("1", "2", "3"))
async def callback_handler(query: types.CallbackQuery):
    if query.data == "1":
        await query.message.reply("Отправьте url видеоролика")
    elif query.data == "2":
        await query.message.reply(read_file(VIDEOS_DB_FILE) or "Файл базы данных пуст или недоступен.")
    elif query.data == "3":
        await query.message.reply(read_file(BAN_LIST_FILE) or "Файл списка пуст или недоступен.")
    await query.answer()


def download_audio(url):
    if not is_supported_video_url(url):
        print("Отклонён URL: разрешены только HTTPS-ссылки YouTube.")
        return None

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    audio_path = None
    try:
        yt = YouTube(url)
        audio = yt.streams.filter(only_audio=True).first()
        if audio is None:
            return None

        # Use a generated filename; never use an untrusted video title as a path.
        audio_path = audio.download(
            output_path=DOWNLOAD_DIR,
            filename=f"{uuid.uuid4().hex}.audio",
        )
        print("Аудио успешно скачано.")
        return audio_path
    except Exception as exc:
        print(f"Ошибка при скачивании аудио: {type(exc).__name__}")
        if audio_path and os.path.isfile(audio_path):
            os.remove(audio_path)
        return None


def transcribe_audio(audio_file):
    try:
        with sr.AudioFile(audio_file) as source:
            audio = recognizer.record(source)
        text = recognizer.recognize_google(audio, language="en-US")
        print("Распознанный текст получен.")
        return text
    except sr.UnknownValueError:
        print("Ошибка распознавания речи")
    except sr.RequestError:
        print("Ошибка сервиса Google Speech Recognition")
    except (OSError, ValueError):
        print("Не удалось прочитать аудиофайл.")
    return None


@dp.message_handler()
async def download_and_transcribe(message: types.Message):
    url = (message.text or "").strip()
    if not is_supported_video_url(url):
        await message.reply("Отправьте корректную HTTPS-ссылку на YouTube.")
        return

    audio_file = download_audio(url)
    if not audio_file:
        await message.reply("Не удалось скачать аудио.")
        return

    try:
        text = transcribe_audio(audio_file)
        if text:
            await message.reply(text)
        else:
            await message.reply("Не удалось распознать речь.")
    finally:
        try:
            os.remove(audio_file)
        except OSError:
            pass


@dp.message_handler(commands=["blis"])
async def blis_handler(message: types.Message):
    # Здесь можно реализовать логику для команды /blis
    pass


def read_file(file_path):
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return file.read()
    except FileNotFoundError:
        print(f"Файл '{file_path}' не найден.")
        return ""
    except OSError:
        print(f"Ошибка при чтении файла '{file_path}'.")
        return ""


if __name__ == "__main__":
    executor.start_polling(dp, skip_updates=True)
