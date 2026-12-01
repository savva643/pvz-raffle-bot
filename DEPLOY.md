# Деплой бота (бесплатно, без карты)

Репозиторий: https://github.com/savva643/pvz-raffle-bot (приватный)

## Вариант A — FadeHost (рекомендую: бесплатно НАВСЕГДА, без карты, без продлений)

1. https://fadehost.com → регистрация (только email).
2. Панель → **Apps → Host something → Telegram bot**.
3. Выбери деплой из **GitHub** → подключи аккаунт → репо `pvz-raffle-bot`.
   (или загрузи файлы вручную: `main.py`, `bot.py`, `requirements.txt`)
4. Env-переменные:
   - `TELEGRAM_BOT_TOKEN` = токен из @BotFather
   - `ADMIN_IDS` = `1147096956`
5. Deploy → бот онлайн 24/7, при крэше рестартует сам.

## Вариант B — другие бесплатные навсегда (тоже без карты)

- https://wickedhost.net — Free план £0 forever, 256 MB, Python
- https://ethiodeploy.com — Free план, Background Worker не спит
- https://ravenhost.space — free tier permanent, вход через Discord

## Вариант C — Pella / Bothost / Botkeep / FreeBot.host

Работают, но у Pella сервер живёт ~2 дня (надо продлевать), у FreeBot — реклама раз в день.

## Если Pella не подойдёт — запасные варианты (тоже без карты)

- **FreeBot.host** — free план, раз в день смотришь короткую рекламу для продления. Загружаешь `main.py` + `bot.py` + `requirements.txt`, токен в настройках.
- **Bothost** — 1 бесплатный бот, 256 MB RAM.
- **FadeHost** — 1 бесплатный бот, деплой из GitHub.

## Важно

- Не запускай бота одновременно на хостинге и локально — один токен = один процесс, иначе конфликты.
- `pvz.db` на хостинге может сбрасываться при редеплое — для реальных клиентов потом переведём на внешнюю БД.
