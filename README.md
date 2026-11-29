# MultiMod-подобный бот (Telegram Business)

Сохраняет удалённые и изменённые сообщения собеседников и исчезающие медиа.

## Запуск
1. В @BotFather: создайте бота → **Bot Settings → Business Mode → Turn on**.
2. `cp .env.example .env` и впишите `BOT_TOKEN`.
3. `pip install -r requirements.txt && python -m bot`
   или `docker build -t multimod . && docker run -d --env-file .env -v $PWD/data:/app/data multimod`

## Подключение (пользователю, нужен Premium)
Настройки → Telegram Business → Чат-боты → @ваш_бот.

## Функции
- 🗑 удалённые сообщения (текст и медиа)
- ✏️ изменённые сообщения (было / стало)
- 🔥 исчезающие фото/видео/голосовые/кружки — ответьте на них любым сообщением
- ⚙️ /settings — вкл/выкл каждого типа уведомлений, /stats — для админов
