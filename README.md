# Блогикум

Учебный проект на Django по спринтам 4–6. В проекте есть лента и категории, регистрация и профили пользователей, публикации с изображениями, комментарии и администрирование.

## Локальный запуск на Windows

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe blogicum/manage.py migrate
.\.venv\Scripts\python.exe blogicum/manage.py loaddata db.json
.\.venv\Scripts\python.exe blogicum/manage.py createsuperuser
.\.venv\Scripts\python.exe blogicum/manage.py runserver
```

Лента доступна на http://127.0.0.1:8000/, админка — на http://127.0.0.1:8000/admin/. Данные из `db.json` загружайте один раз в чистую базу. Учебные авторы из файла не могут войти. Для демонстрации регистрации создайте отдельный аккаунт на сайте.

## Тесты

```powershell
.\.venv\Scripts\python.exe -m pytest
```
