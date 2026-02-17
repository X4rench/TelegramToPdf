"""
Скрипт для получения списка всех доступных чатов, каналов и групп с их ID.

Полезно для работы с закрытыми каналами, которые не имеют публичного username.
"""

import asyncio
from pathlib import Path

from telethon import TelegramClient
from telethon.tl.types import Channel, Chat, User


# Можно указать значения здесь, тогда их не придётся вводить каждый раз.
# ОБЯЗАТЕЛЬНО: не коммить сюда реальные персональные данные (api_id, api_hash, телефон, токен бота).
PRESET_API_ID: int | None = None  # пример: 123456
PRESET_API_HASH: str = ""  # пример: "0123456789abcdef0123456789abcdef"
PRESET_PHONE_OR_BOT: str = ""  # пример: "+79998887766" или "bot:123456:ABC-DEF..."


def ask_credentials() -> tuple[int, str, str]:
    """Запрашивает/берёт из пресетов api_id, api_hash и номер/токен."""
    # api_id
    if PRESET_API_ID is not None:
        api_id_str = str(PRESET_API_ID)
    else:
        api_id_str = input("Введите api_id (из my.telegram.org): ").strip()
        if not api_id_str:
            raise ValueError("api_id обязателен для работы")
    
    # api_hash
    if PRESET_API_HASH:
        api_hash = PRESET_API_HASH.strip()
    else:
        api_hash = input("Введите api_hash: ").strip()
        if not api_hash:
            raise ValueError("api_hash обязателен для работы")
    
    # номер телефона / токен бота
    if PRESET_PHONE_OR_BOT:
        phone_or_bot_token = PRESET_PHONE_OR_BOT.strip().replace(" ", "")
    else:
        phone_or_bot_token = input(
            "Введите номер телефона (+7...) ИЛИ bot-токен в формате 'bot:<token>': "
        ).strip().replace(" ", "")
        if not phone_or_bot_token:
            raise ValueError("Номер телефона или токен бота обязателен")
    
    return int(api_id_str), api_hash, phone_or_bot_token


async def get_all_chats(api_id: int, api_hash: str, phone_or_bot_token: str) -> None:
    """
    Получает список всех доступных чатов, каналов и групп.
    """
    # Определяем, работаем ли как бот
    if phone_or_bot_token.startswith("bot:"):
        bot_token = phone_or_bot_token.removeprefix("bot:")
        session_name = "session_bot_ids"
        client = TelegramClient(session_name, api_id, api_hash).start(bot_token=bot_token)
    else:
        phone = phone_or_bot_token
        session_name = "session_user_ids"
        client = TelegramClient(session_name, api_id, api_hash)

    async with client:
        if not phone_or_bot_token.startswith("bot:"):
            # Авторизация пользователя (при первом запуске попросит код)
            await client.start(phone=phone)

        print("Загрузка списка чатов, каналов и групп...")
        print("-" * 80)

        channels = []
        groups = []
        chats = []
        users = []

        async for dialog in client.iter_dialogs():
            entity = dialog.entity
            
            # Определяем тип сущности
            if isinstance(entity, Channel):
                if entity.broadcast:  # Это канал
                    channels.append({
                        "id": entity.id,
                        "title": entity.title,
                        "username": getattr(entity, "username", None),
                        "access_hash": getattr(entity, "access_hash", None),
                    })
                else:  # Это группа (супергруппа)
                    groups.append({
                        "id": entity.id,
                        "title": entity.title,
                        "username": getattr(entity, "username", None),
                        "access_hash": getattr(entity, "access_hash", None),
                    })
            elif isinstance(entity, Chat):
                chats.append({
                    "id": entity.id,
                    "title": entity.title,
                })
            elif isinstance(entity, User):
                if not entity.bot:  # Пропускаем ботов
                    users.append({
                        "id": entity.id,
                        "first_name": entity.first_name,
                        "last_name": getattr(entity, "last_name", None),
                        "username": getattr(entity, "username", None),
                    })

        # Выводим результаты
        print("\n📢 КАНАЛЫ (Channels):")
        print("=" * 80)
        if channels:
            for ch in sorted(channels, key=lambda x: x["title"]):
                username_str = f"@{ch['username']}" if ch["username"] else "(без username, закрытый)"
                print(f"Название: {ch['title']}")
                print(f"  ID: {ch['id']}")
                print(f"  Username: {username_str}")
                print(f"  Для использования: {ch['id']} или id:{ch['id']}")
                print()
        else:
            print("Каналов не найдено.")
        
        print("\n👥 ГРУППЫ (Groups/Supergroups):")
        print("=" * 80)
        if groups:
            for gr in sorted(groups, key=lambda x: x["title"]):
                username_str = f"@{gr['username']}" if gr["username"] else "(без username, закрытая)"
                print(f"Название: {gr['title']}")
                print(f"  ID: {gr['id']}")
                print(f"  Username: {username_str}")
                print(f"  Для использования: {gr['id']} или id:{gr['id']}")
                print()
        else:
            print("Групп не найдено.")

        print("\n💬 ЧАТЫ (Chats):")
        print("=" * 80)
        if chats:
            for ch in sorted(chats, key=lambda x: x["title"]):
                print(f"Название: {ch['title']}")
                print(f"  ID: {ch['id']}")
                print(f"  Для использования: {ch['id']} или id:{ch['id']}")
                print()
        else:
            print("Чатов не найдено.")

        # Сохраняем в файл
        output_file = Path("channel_ids.txt")
        with output_file.open("w", encoding="utf-8") as f:
            f.write("# Список доступных каналов, групп и чатов с их ID\n")
            f.write("# Формат: ID | Название | Username (если есть)\n")
            f.write("# Используйте ID для закрытых каналов в telegram_to_pdf.py\n")
            f.write("#" * 80 + "\n\n")
            
            if channels:
                f.write("=== КАНАЛЫ ===\n")
                for ch in sorted(channels, key=lambda x: x["title"]):
                    username_str = f"@{ch['username']}" if ch["username"] else "(закрытый)"
                    f.write(f"{ch['id']} | {ch['title']} | {username_str}\n")
                f.write("\n")
            
            if groups:
                f.write("=== ГРУППЫ ===\n")
                for gr in sorted(groups, key=lambda x: x["title"]):
                    username_str = f"@{gr['username']}" if gr["username"] else "(закрытая)"
                    f.write(f"{gr['id']} | {gr['title']} | {username_str}\n")
                f.write("\n")
            
            if chats:
                f.write("=== ЧАТЫ ===\n")
                for ch in sorted(chats, key=lambda x: x["title"]):
                    f.write(f"{ch['id']} | {ch['title']} | (чат)\n")

        print(f"\n✅ Результаты сохранены в файл: {output_file}")
        print("\n💡 Как использовать ID:")
        print("   - В telegram_to_pdf.py укажите ID канала в формате: -1001234567890")
        print("   - Или в формате: id:-1001234567890")
        print("   - Или просто добавьте ID в channels.txt (по одному на строку)")


def main():
    print("=== Получение ID чатов, каналов и групп Telegram ===")
    print()
    
    try:
        api_id, api_hash, phone_or_bot_token = ask_credentials()
    except ValueError as e:
        print(f"Ошибка: {e}")
        return
    
    print()
    asyncio.run(get_all_chats(api_id, api_hash, phone_or_bot_token))


if __name__ == "__main__":
    main()

