# Как залить проект на GitHub (2 минуты)

> 🌐 English version: [GITHUB_SETUP.md](GITHUB_SETUP.md)

## 1. Создай репозиторий
Открой https://github.com/new
- Name: `black-hole-mvp` (или своё)
- **Private** — если хочешь, чтобы код видели только ты (рекомендую на старте).
- **Public** — если готов открыть код всем (лицензия MIT уже внутри).
- НЕ добавляй README/.gitignore от GitHub — они уже в архиве.

## 2. Распакуй архив и инициализируй git
```
tar -xzf black-hole-mvp-prototype.tar.gz
cd black-hole-mvp
git init -b main
git add .
git commit -m "Black Hole MVP: relay server + CLI client (BH v0.1)"
```

## 3. Свяжи с GitHub и запушь
Замените ВАШ_ЛОГИН и ИМЯ_РЕПОЗИТОРИЯ:
```
git remote add origin https://github.com/ВАШ_ЛОГИН/ИМЯ_РЕПОЗИТОРИЯ.git
git push -u origin main
```
При первом push GitHub попросит войти — браузер или Personal Access Token (Settings → Developer settings → Tokens).

## Что внутри уже готово для репозитория
- README.md — описание и запуск
- .gitignore — исключает БД, __pycache__, .env
- LICENSE — MIT (замени Copyright-строку на своё имя, если хочешь)
- Тесты: `python tests/smoke_test.py`

## Проверка секретов перед публикацией
В коде только dev-значения по умолчанию (BH_SECRET, BH_PEPPER, disc_salt) — они помечены
как «change me» и переопределяются через переменные окружения. Реальных секретов
и персональных данных в репозитории нет. Если позже добавишь ключи SMS-шлюза —
держи их только в .env (он в .gitignore) и в переменных окружения сервера.
