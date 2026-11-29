# Black Hole MVP — скелет прототипа (M1)

> 🌐 English version: [README.md](README.md)

Рабочий скелет relay-сервера и CLI-клиента по спецификации BH v0.1.
Назначение: обкатка API-контрактов и жизненного цикла (регистрация → дискавери → комнаты → сообщения → sync). Это прототип, не продакшн-код.

## Что реализовано
- Регистрация: OTP-поток (в DEV-режиме OTP возвращается в ответе `dev_otp` и печатается в лог сервера — SMS-шлюз не подключён).
- Токены: HMAC-подписанные access/refresh (для прототипа; в проде — JWT с Ed25519).
- Дискавери: клиент шлёт HMAC-хеши номеров, сервер отвечает present/absent. Соль дискавери выдаётся через GET /bootstrap (публичная соль с rate-limit — известный trade-off, как у Signal; перебор «наличия» mitigated лимитами; в открытых вопросах спеки §16).
- Комнаты: создание, участники; ключ комнаты генерирует КЛИЕНТ, сервер ключей не видит.
- Сообщения: конверты по спецификации (msg_id, room_id, sender, kind=app/control), доставка через WS + очередь событий (GET /sync).
- E2EE в скелете: demo-слой. Если установлен PyNaCl — реальные AES/Salsa-поли1305 шифры (SecretBox для комнат, Box для 1:1-передачи ключей). Если PyNaCl нет — деградация в base64 с флагом demo_e2ee:true (НЕ безопасно, только для отладки форматов). Полноценный MLS (OpenMLS, Rust) — следующий шаг, интерфейс конвертов уже совместим.

## Запуск сервера
```
pip install -r requirements.txt
uvicorn server.main:app --port 8917
# DEV-режим (OTP в ответе): BH_DEV=1 (по умолчанию)
```

## Запуск клиента
```
python -m client.bh_client register +79990001122
python -m client.bh_client verify 123456
python -m client.bh_client whoami
python -m client.bh_client discover +79990001133 +79990004455
python -m client.bh_client create-room "Тестовая комната"
python -m client.bh_client send <room_id> "Привет!"
python -m client.bh_client sync
```

## Smoke-тест
```
python tests/smoke_test.py   # поднимает сервер на 8917 и прогоняет два клиента
```

## Структура
- server/ — FastAPI relay (db.py — SQLite, tokens.py — HMAC-токены, main.py — эндпоинты, WS)
- client/ — CLI-клиент (генерация ключей, OTP, дискавери, комнаты, send/sync, demo-E2EE)
- tests/ — smoke-тест полного цикла двух клиентов

## Что осознанно НЕ реализовано (следующие шаги)
- MLS/OpenMLS (Rust): групповое шифрование заменено demo-комнатным ключом; интерфейс конвертов совместим.
- Push (FCM/APNs), медиа-блобы на S3, звонки.
- Федерация relay-серверов.
- Продакшн-секреты: pepper/соль/ключ подписи — через env/HSM.
