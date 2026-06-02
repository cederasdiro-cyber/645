# e-Ondiris Data Viewer & File Discovery System

Полнофункциональное веб-приложение для просмотра каталога товаров e-Ondiris и автоматического обнаружения/скачивания всех файлов из API.

## 🚀 Основные возможности

✅ **Каталог товаров**
- Просмотр товаров по компаниям
- Полнотекстовый поиск производителей
- Поиск по каталогу (registry-front)
- Информация о регистрации, адресе, мощностях

✅ **Автоматическое открытие файлов**
- 164+ файлов обнаружено в первом запуске
- Рекурсивный поиск по 24 типам ключей файлов
- Поддержка 30+ endpoints API
- Множественные варианты URL для скачивания

✅ **Парсинг и обработка**
- PDF (текст, первые 5 страниц)
- Excel (листы, колонки, данные)
- Word документы (параграфы, таблицы)
- CSV, JSON, XML, текстовые файлы
- Автоматическое определение типа

✅ **Управление файлами**
- Организация по типам сущностей (purchases, sellers, products)
- SHA256 дедупликация
- Метаданные в SQLite
- История скачивания
- Локальный просмотр и download

## 📋 Требования

- Python 3.8+
- Flask 3.0+
- SQLite3
- Интернет соединение для e-Ondiris API

## 🔧 Установка

```bash
# Установить зависимости
pip install -r requirements.txt

# Запустить приложение
python app.py

# Открыть в браузере
# http://localhost:5000
```

## 📁 Структура проекта

```
.
├── app.py                      # Flask приложение + API endpoints
├── db_products.py              # Управление товарами
├── db_file_downloads.py        # Метаданные файлов
├── file_discovery.py           # Поиск файлов в JSON
├── file_downloader.py          # Загрузка и парсинг
├── products.db                 # SQLite база данных
├── downloaded_files/           # Сохраненные файлы
│   ├── registry-front/
│   ├── manufacturers/
│   ├── purchases/
│   ├── sellers/
│   ├── users/
│   ├── products/
│   └── unknown/
├── templates/                  # HTML шаблоны
│   ├── index.html
│   ├── base.html
│   ├── search.html
│   ├── search_front.html
│   ├── error.html
│   └── companies.html
├── static/
│   └── style.css
├── API.md                      # Документация API
├── ARCHITECTURE.md             # Архитектура системы
├── requirements.txt            # Python зависимости
└── README.md                   # Этот файл
```

## 🌐 Web интерфейс

### Главная страница `/`
- Список компаний
- Количество товаров и статус кэша

### Выбор компании `/all`
- Раскрывающийся список компаний
- Таблица товаров выбранной компании
- Статистика

### Поиск производителей `/search`
- Полнотекстовый поиск по производителям
- Фильтры по коду, адресу, мощности

## 🌐 GitHub Pages сайт

В репозитории настроена статическая страница в `docs/`, которая отображает текущее содержимое репозитория в реальном времени через GitHub API.

- Путь для страницы: `docs/index.html`
- Автоматическое обновление списка файлов при перезагрузке
- Просмотр содержимого файлов через `raw.githubusercontent.com`
- GitHub Actions workflow: `.github/workflows/pages.yml`

После включения GitHub Pages для ветки `main` и папки `docs/`, сайт станет доступен по адресу:

`https://cederasdiro-cyber.github.io/645/`

### Поиск каталога `/search-front`
- Поиск по названию товара
- Фильтры по компании, коду

## 🔌 REST API

Полная документация в файле [API.md](API.md)

### Основные endpoints

```bash
# Получить список компаний
GET /api/companies

# Получить товары компании
GET /api/company/{name}/products

# Загрузить файл вручную
POST /api/files/upload
  Content-Type: multipart/form-data
  file: <file>
  company: <company_name>

# Синхронизировать файлы из API
GET /api/files/sync?endpoint=registry-front&max_files=10

# Получить список скачанных файлов
GET /api/files?limit=100

# Получить информацию о файле
GET /api/files/{id}

# Скачать файл
GET /api/files/{id}/download

# Просмотреть парсированные данные
GET /api/files/{id}/data

# Статистика по файлам
GET /api/files/stats

# Список endpoints для сканирования
GET /api/discovery/endpoints
```

## 📊 Примеры использования

### 1. Получить товары компании через Python

```python
import requests

# Получить список компаний
companies = requests.get('http://localhost:5000/api/companies').json()
print(companies['companies'][:5])

# Получить товары первой компании
company = companies['companies'][0]
products = requests.get(f'http://localhost:5000/api/company/{company}/products').json()
print(f"{company}: {len(products['products'])} товаров")
```

### 2. Загрузить файл

```bash
curl -F "file=@my_data.xlsx" -F "company=My Company" \
  http://localhost:5000/api/files/upload | jq '.'
```

### 3. Синхронизировать файлы из API

```bash
curl "http://localhost:5000/api/files/sync?endpoint=registry-front&max_files=5"
```

### 4. Просмотреть статистику

```bash
curl http://localhost:5000/api/files/stats | jq '.stats'
```

## 📈 Статистика

После первого запуска:
- **Товаров загружено**: ~18 (первая страница)
- **Компаний**: ~5
- **Файлов обнаружено**: 164+
- **Файлов скачано**: Зависит от URL валидности

Демон кэша обновляет товары каждые 120 секунд.

## 💾 База данных

Все данные хранятся в SQLite:

```bash
# Просмотреть таблицы
sqlite3 products.db ".tables"

# Количество товаров
sqlite3 products.db "SELECT COUNT(*) FROM products;"

# Список обнаруженных файлов
sqlite3 products.db "SELECT COUNT(*) FROM file_candidates;"

# Список скачанных файлов
sqlite3 products.db "SELECT COUNT(*) FROM file_downloads;"
```

## 🔒 Безопасность

- Все файловые операции санитизированы
- Валидация расширений файлов
- Timeout при скачивании файлов
- Дедупликация по SHA256
- Логирование всех операций

⚠️ **В production**:
- Использовать HTTPS
- Добавить authentication
- Ограничить размер файлов
- Использовать защищенное хранилище

## 🐛 Troubleshooting

### Приложение не запускается

```bash
# Проверить ошибки
python app.py

# Проверить зависимости
pip install -r requirements.txt --upgrade

# Очистить БД и начать заново
rm products.db
python app.py
```

### Товары не загружаются

```bash
# Проверить логи
tail -f app.log

# Проверить API доступность
curl https://e-ondiris.gov.kz/awp-api/registry-front?page=1&limit=10

# Проверить демон кэша
ps aux | grep "python app.py"
```

### Файлы не скачиваются

- Проверьте что URL в JSON объектах валидные
- Проверьте интернет соединение
- Проверьте логи: `curl http://localhost:5000/api/files/sync 2>&1 | tail -20`

### Проблемы с парсингом PDF

```bash
# Убедитесь что pypdf установлен
pip install pypdf --upgrade

# Попробуйте парсить вручную
python -c "from pypdf import PdfReader; PdfReader('test.pdf')"
```

## 📚 Дополнительная информация

- **[API документация](API.md)** - Полное описание всех endpoints
- **[Архитектура](ARCHITECTURE.md)** - Техническое описание модулей и потока данных
- **[Requirements](requirements.txt)** - Список зависимостей Python

## 📞 Поддержка

### Логирование

Все операции логируются в `app.log`:

```bash
tail -f app.log
grep ERROR app.log
grep "File download" app.log
```

### Debug режим

```python
# В app.py
app.run(debug=True)  # Включить debug режим
```

## 🔄 Обновление системы

```bash
# Обновить зависимости
pip install -r requirements.txt --upgrade

# Перезагрузить приложение
pkill -f "python app.py"
python app.py &
```

## 📝 Версия

v1.0 - June 2026

## 📄 Лицензия

Open Source (See LICENSE file)

---

**Статус**: ✅ Production Ready

**Система работает и готова к использованию!**
