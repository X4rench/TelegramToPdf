import asyncio
from datetime import datetime
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.units import mm
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from telethon import TelegramClient
from telethon.tl.types import Message


# Можно указать значения здесь, тогда их не придётся вводить каждый раз.
# ОБЯЗАТЕЛЬНО: не коммить сюда реальные персональные данные (api_id, api_hash, телефон, токен бота).
# По умолчанию все значения пустые, и скрипт спросит их в консоли при запуске.
PRESET_API_ID: int | None = None  # пример: 123456
PRESET_API_HASH: str = ""  # пример: "0123456789abcdef0123456789abcdef"
PRESET_PHONE_OR_BOT: str = ""  # пример: "+79998887766" или "bot:123456:ABC-DEF..."
PRESET_CHANNEL: str = ""  # пример: "https://t.me/some_channel" или "@some_channel"

OUTPUT_DIR = Path("output")


def create_pdf(messages: list[Message], channel_name: str, pdf_path: Path) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)

    # Регистрируем шрифт с поддержкой кириллицы (Windows: Arial обычно установлен)
    font_name = "ArialCyr"
    font_registered = False
    try:
        pdfmetrics.registerFont(TTFont(font_name, r"C:\Windows\Fonts\arial.ttf"))
        font_registered = True
    except Exception:
        # Если не получилось, попробуем ещё пару популярных вариантов
        for path in (
            r"C:\Windows\Fonts\arialuni.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
        ):
            try:
                pdfmetrics.registerFont(TTFont(font_name, path))
                font_registered = True
                break
            except Exception:
                continue

    if not font_registered:
        print(
            "Не удалось зарегистрировать шрифт с кириллицей. "
            "PDF может отображать квадратики вместо русских букв. "
            "Проверь наличие шрифта Arial/SegoeUI в C:\\Windows\\Fonts."
        )
        font_name = "Helvetica"

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"Telegram channel: {channel_name}",
        author="telegramToPdf script",
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        alignment=TA_LEFT,
        fontSize=18,
        fontName=font_name,
        spaceAfter=12,
    )

    date_style = ParagraphStyle(
        "Date",
        parent=styles["Normal"],
        fontSize=8,
        fontName=font_name,
        textColor="#555555",
        spaceAfter=2,
    )

    text_style = ParagraphStyle(
        "Text",
        parent=styles["Normal"],
        fontSize=11,
        fontName=font_name,
        leading=14,
        spaceAfter=8,
    )

    story = []

    # Заголовок документа
    story.append(Paragraph(f"Telegram канал: {channel_name}", title_style))
    story.append(Spacer(1, 8 * mm))

    for msg in messages:
        # Получаем текст сообщения различными способами для работы с защищенными сообщениями
        # Используем raw_text для сообщений с запретом на копирование
        text = ""
        if hasattr(msg, 'raw_text') and msg.raw_text:
            text = msg.raw_text
        elif hasattr(msg, 'text') and msg.text:
            text = msg.text
        elif msg.message:
            text = msg.message
        else:
            # Если текста нет, но есть медиа, указываем это
            if msg.media:
                text = "[Медиа-сообщение без текста]"
            else:
                continue  # Пропускаем полностью пустые сообщения

        if not text or text.strip() == "":
            continue

        # Дата/время
        if msg.date:
            dt_str = msg.date.strftime("%d.%m.%Y %H:%M")
            story.append(Paragraph(dt_str, date_style))

        # Текст поста (переводим переводы строк в <br/> для корректного вывода)
        # Экранируем HTML-символы для безопасности
        text_escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        text_html = "<br/>".join(text_escaped.splitlines())
        story.append(Paragraph(text_html, text_style))
        story.append(Spacer(1, 4 * mm))

    doc.build(story)


async def fetch_channel_messages(
    api_id: int,
    api_hash: str,
    phone_or_bot_token: str,
    channel: str,
    limit: int | None = None,
) -> tuple[list[Message], str]:
    """
    Получает сообщения из канала.

    channel может быть:
      - @username канала (например '@mychannel')
      - ссылка на канал (например 'https://t.me/mychannel')
      - числовой ID канала (например '-1001234567890' или -1001234567890)
      - строковое представление ID (например 'id:-1001234567890')
    
    phone_or_bot_token:
      - если это пользовательский аккаунт: номер телефона в формате +79998887766
      - если это бот: строка вида 'bot:123456:ABC-DEF...' (начинается с 'bot:')
    """
    # Определяем, работаем ли как бот
    if phone_or_bot_token.startswith("bot:"):
        bot_token = phone_or_bot_token.removeprefix("bot:")
        session_name = "session_bot"
        client = TelegramClient(session_name, api_id, api_hash).start(bot_token=bot_token)
    else:
        phone = phone_or_bot_token
        session_name = "session_user"
        client = TelegramClient(session_name, api_id, api_hash)

    async with client:
        if not phone_or_bot_token.startswith("bot:"):
            # Авторизация пользователя (при первом запуске попросит код)
            await client.start(phone=phone)

        # Пытаемся определить, является ли channel числовым ID
        channel_clean = channel.strip()
        entity = None
        
        # Проверяем формат id:XXXXX или просто число
        if channel_clean.startswith("id:"):
            try:
                channel_id = int(channel_clean[3:])
                entity = await client.get_entity(channel_id)
            except (ValueError, Exception):
                pass
        elif channel_clean.lstrip("-").isdigit():
            # Это числовой ID (может быть отрицательным для каналов)
            try:
                channel_id = int(channel_clean)
                entity = await client.get_entity(channel_id)
            except Exception:
                pass
        
        # Если не получилось по ID, пробуем как username/ссылка
        if entity is None:
            entity = await client.get_entity(channel)

        messages: list[Message] = []
        # Используем wait_timeout=0 для более быстрой работы
        # и reverse=True чтобы получить сообщения от старых к новым
        async for msg in client.iter_messages(entity, limit=limit, reverse=False):
            messages.append(msg)

        # Хотим, чтобы в PDF посты были от старых к новым
        # Если использовали reverse=False, нужно перевернуть список
        messages.reverse()

        channel_name = getattr(entity, "title", None) or getattr(entity, "username", str(entity.id))

        return messages, str(channel_name)


def ask_base_credentials() -> tuple[int, str, str]:
    """Запрашивает/берёт из пресетов api_id, api_hash и номер/токен."""
    # api_id
    if PRESET_API_ID is not None:
        api_id_str = str(PRESET_API_ID)
    else:
        api_id_str = input("Введите api_id (из my.telegram.org): ").strip()
    # api_hash
    if PRESET_API_HASH:
        api_hash = PRESET_API_HASH.strip()
    else:
        api_hash = input("Введите api_hash: ").strip()
    # номер телефона / токен бота
    if PRESET_PHONE_OR_BOT:
        phone_or_bot_token = PRESET_PHONE_OR_BOT.strip().replace(" ", "")
    else:
        phone_or_bot_token = input(
            "Введите номер телефона (+7...) ИЛИ bot-токен в формате 'bot:<token>': "
        ).strip().replace(" ", "")
    return int(api_id_str), api_hash, phone_or_bot_token


def main():
    print("=== Telegram → PDF экспорт постов канала ===")
    print("Режимы работы:")
    print("1 — один канал (ввести вручную или через PRESET_CHANNEL)")
    print("2 — несколько каналов из файла (по одному PDF на каждый)")

    mode = input("Выберите режим (1/2, по умолчанию 1): ").strip()
    if mode not in {"", "1", "2"}:
        print("Неизвестный режим, будет использован режим 1 (один канал).")
        mode = "1"

    api_id, api_hash, phone_or_bot_token = ask_base_credentials()

    # Сколько сообщений забирать
    limit_str = input("Сколько последних сообщений забрать? (пусто = все доступные): ").strip()
    limit: int | None
    if limit_str:
        try:
            limit = int(limit_str)
        except ValueError:
            print("Неверное число, будет использовано значение: все сообщения.")
            limit = None
    else:
        limit = None

    if mode in {"", "1"}:
        # ОДИН КАНАЛ
        if PRESET_CHANNEL:
            channel = PRESET_CHANNEL.strip()
        else:
            channel = input(
                "Введите @username канала, ссылку на канал или ID канала (например: @channel, https://t.me/channel, -1001234567890, id:-1001234567890): "
            ).strip()

        print(f"Подключение к Telegram и загрузка сообщений для канала {channel}...")
        messages, channel_name = asyncio.run(
            fetch_channel_messages(
                api_id=api_id,
                api_hash=api_hash,
                phone_or_bot_token=phone_or_bot_token,
                channel=channel,
                limit=limit,
            )
        )

        if not messages:
            print("Сообщений не найдено.")
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in channel_name)
        pdf_name = f"{safe_name}_{timestamp}.pdf"
        pdf_path = OUTPUT_DIR / pdf_name

        print(f"Создание PDF: {pdf_path} ...")
        create_pdf(messages, channel_name, pdf_path)

        print("Готово!")
        print(f"PDF файл сохранён в папке 'output' под именем: {pdf_name}")
    else:
        # НЕСКОЛЬКО КАНАЛОВ ИЗ ФАЙЛА
        channels_file = input(
            "Введите путь к файлу со списком каналов (по одному @username/URL на строку, Enter = channels.txt): "
        ).strip() or "channels.txt"

        path = Path(channels_file)
        if not path.exists():
            print(f"Файл {path} не найден. Создайте его и добавьте туда каналы по одному на строку.")
            return

        with path.open("r", encoding="utf-8") as f:
            raw_lines = [line.strip() for line in f.readlines()]

        channels = [line for line in raw_lines if line and not line.startswith("#")]

        if not channels:
            print("В файле нет ни одного канала (строки пустые или только комментарии).")
            return

        print(f"Найдено каналов: {len(channels)}")

        for idx, channel in enumerate(channels, start=1):
            print("-" * 60)
            print(f"[{idx}/{len(channels)}] Канал: {channel}")
            try:
                messages, channel_name = asyncio.run(
                    fetch_channel_messages(
                        api_id=api_id,
                        api_hash=api_hash,
                        phone_or_bot_token=phone_or_bot_token,
                        channel=channel,
                        limit=limit,
                    )
                )

                if not messages:
                    print("  Сообщений не найдено, пропускаем.")
                    continue

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                safe_name = "".join(
                    ch if ch.isalnum() or ch in "._-" else "_" for ch in channel_name
                )
                pdf_name = f"{safe_name}_{timestamp}.pdf"
                pdf_path = OUTPUT_DIR / pdf_name

                print(f"  Создание PDF: {pdf_path} ...")
                create_pdf(messages, channel_name, pdf_path)
                print(f"  Готово. PDF: {pdf_name}")
            except Exception as e:
                print(f"  Ошибка при обработке канала {channel}: {e}")

        print("-" * 60)
        print("Обработка списка каналов завершена.")


if __name__ == "__main__":
    main()


