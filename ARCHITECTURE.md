# Архитектура системы скачивания файлов

## Обзор

Система состоит из нескольких модулей, которые работают вместе для автоматического открытия, скачивания и парсинга файлов с e-Ondiris API.

```
┌─────────────────────────────────────────────────────────────┐
│                    Flask Web Application                    │
│                        app.py                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  /api/files/*│  │  /api/sync   │  │  /upload     │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
  ┌────────────┐     ┌────────────┐     ┌────────────────┐
  │   File     │     │   File     │     │  File          │
  │ Discovery  │     │ Downloader │     │  Database      │
  │            │     │            │     │                │
  │ (API JSON) │     │ (HTTP GET) │     │ (SQLite)       │
  └────────────┘     └────────────┘     └────────────────┘
        │                   │                   │
        └───────────────────┼───────────────────┘
                            │
                            ▼
                    ┌──────────────┐
                    │  /files/...  │
                    │  folder      │
                    │  structure   │
                    └──────────────┘
```

## Модули

### 1. app.py - Flask приложение

**Назначение**: Основное веб-приложение с REST API

**Ключевые функции**:
- `cache_worker()` - фоновый демон для загрузки товаров
- `fetch_registry()` - получение данных из API
- `sync_files_from_response()` - поиск файлов в JSON ответах
- `download_file_candidate()` - скачивание одного файла
- Routes для загрузки, скачивания, просмотра файлов

**Зависимости**:
- Flask 3.0+
- requests (HTTP клиент)
- db_products (товары)
- db_file_downloads (метаданные файлов)
- file_discovery (поиск файлов)
- file_downloader (сохранение файлов)

### 2. db_products.py - Товары

**Назначение**: Управление таблицей товаров и их историей

**Таблицы**:
- `products` - основные данные товаров
- `product_search_history` - история поиска
- `product_events` - события товаров

**Функции**:
- `init_db()` - инициализация таблиц
- `add_or_update_product()` - добавить/обновить товар
- `search_products()` - поиск
- `get_stats()` - статистика
- `export_to_json()` - экспорт

### 3. db_file_downloads.py - Метаданные файлов

**Назначение**: Отслеживание скачанных файлов и их метаданных

**Таблицы**:
- `file_downloads` - информация о скачанных файлах (SHA256, размер, путь, etc.)
- `file_candidates` - найденные файлы, ожидающие скачивания
- `endpoint_discovery` - какие endpoints имеют файлы

**Функции**:
- `init_file_downloads_tables()` - создание таблиц
- `add_file_download()` - добавить скачанный файл
- `add_file_candidate()` - добавить кандидата
- `update_file_parsing()` - обновить статус парсинга
- `get_downloaded_files()` - получить список файлов
- `get_file_candidates()` - получить кандидатов
- `mark_candidate_processed()` - отметить как обработанного
- `get_file_stats()` - статистика

**Ключевые поля**:
- `sha256_hash` - для дедупликации (UNIQUE constraint)
- `parse_status` - статус парсинга (pending, parsed, error)
- `parsed_metadata` - JSON с результатами парсинга
- `source_endpoint` - откуда пришел файл
- `source_entity_type` - тип сущности (purchase, seller, product, etc.)

### 4. file_discovery.py - Поиск файлов

**Назначение**: Рекурсивный поиск файлов в JSON API ответах

**Ключевые функции**:
- `find_file_candidates_recursive(data, source_context, max_depth=10)`
  - Рекурсивно ищет 24 ключа файлов (file, files, document, attachment, url, href, fileId, downloadUrl, etc.)
  - Возвращает список кандидатов с нормализованными данными

- `build_download_urls(candidate_data)`
  - Формирует несколько вариантов URL для попыток скачивания
  - Поддерживает абсолютные, относительные и ID-based URL

- `get_discover_endpoints()`
  - Возвращает список 30+ endpoints для сканирования:
    - registry-front, ktp-registry-manufacturers
    - purchases, sellers, users
    - certificates, documents, manufacturers
    - и другие

- `is_interesting_file(filename)`
  - Проверяет валидность расширения файла
  - Поддерживает: pdf, xlsx, xls, docx, doc, csv, txt, json, xml, zip, jpg, png, etc.

**Алгоритм поиска**:
```
1. Рекурсивно обходит JSON структуру
2. Для каждого ключа проверяет 24 файл-related ключа
3. Для каждого значения:
   - Если выглядит как URL - проверяет расширение
   - Если объект/массив - рекурсивно ищет внутри
4. Нормализует результаты:
   - Извлекает имя файла из URL
   - Добавляет контекст (где найден, в каком endpoint)
   - Генерирует альтернативные URL варианты
```

**Пример работы**:
```python
response = {
  "data": {
    "files": ["file1.pdf", "file2.xlsx"],
    "document_url": "https://api.example.com/files/doc.pdf",
    "items": [
      {"fileId": "123", "name": "item1"},
      {"attachment": "https://api.example.com/files/attach.docx"}
    ]
  }
}

candidates = find_file_candidates_recursive(response)
# Вернет:
# [
#   {"name": "file1.pdf", "url": "file1.pdf", ...},
#   {"name": "file2.xlsx", "url": "file2.xlsx", ...},
#   {"name": "doc.pdf", "url": "https://api.example.com/files/doc.pdf", ...},
#   {"name": "attach.docx", "url": "https://api.example.com/files/attach.docx", ...}
# ]
```

### 5. file_downloader.py - Загрузка и парсинг

**Назначение**: Скачивание файлов с сохранением и парсингом

**Ключевые функции**:
- `save_file(content, filename, entity_type, original_url)`
  - Сохраняет файл в структурированную папку
  - Вычисляет SHA256 хеш
  - Автоматически парсит файл
  - Возвращает `{saved: True, saved_path: ..., sha256: ..., parse_result: ...}`

- `parse_file(file_path)`
  - Автоматически определяет тип файла по расширению
  - Вызывает соответствующую функцию парсинга
  - Возвращает структурированные данные

- Специализированные парсеры:
  - `parse_pdf_file()` - использует pypdf, извлекает текст (первые 5 страниц)
  - `parse_excel_file()` - использует pandas, извлекает листы, колонки, preview
  - `parse_docx_file()` - использует python-docx, извлекает параграфы, таблицы
  - `parse_text_file()` - простое чтение текста

- `sanitize_filename(filename)`
  - Удаляет запрещенные символы Windows: `<>:"/\|?*`
  - Ограничивает длину 255 символов
  - Гарантирует валидное имя на всех ОС

- `compute_sha256(file_path)`
  - Вычисляет хеш файла для дедупликации

**Структура папок**:
```
downloaded_files/
├── registry-front/      # files from registry-front API
├── manufacturers/       # файлы производителей
├── purchases/          # файлы закупок
├── sellers/            # файлы продавцов
├── users/              # файлы пользователей
├── products/           # файлы товаров
├── documents/          # документы
├── certificates/       # сертификаты
└── unknown/            # неклассифицированные
```

## Поток данных

### Сценарий 1: Ручная загрузка файла

```
1. User uploads file via /api/files/upload
2. file_downloader.save_file()
   - Сохраняет в папку
   - Парсит файл
   - Вычисляет SHA256
3. db_file_downloads.add_file_download()
   - Добавляет в таблицу file_downloads
   - Проверяет UNIQUE(sha256_hash) - предотвращает дубликаты
4. Response с parse_result
```

### Сценарий 2: Автоматический поиск и скачивание

```
1. GET /api/files/sync?endpoint=registry-front
2. app.api_sync_files()
   - Вызывает fetch_registry_front() для получения JSON
3. app.sync_files_from_response()
   - Вызывает file_discovery.find_file_candidates_recursive()
   - Добавляет в file_candidates через db_file_downloads.add_file_candidate()
4. app.download_file_candidate()
   - Для каждого кандидата:
     - Генерирует download URLs через file_discovery.build_download_urls()
     - Пытается скачать через requests.get()
     - Вызывает file_downloader.save_file()
     - Добавляет в file_downloads
5. Response с количеством найденных и скачанных
```

### Сценарий 3: Просмотр файла

```
1. GET /api/files/1
2. db_file_downloads.get_downloaded_files()
3. Response с метаданными (сохраненный путь, размер, хеш, parse_result, etc.)
```

## Обработка ошибок

### Обработка сетевых ошибок

```python
# При скачивании файла
for url in urls:
    try:
        response = session.get(url, timeout=30)
        if response.status_code == 200:
            # Success
            break
    except Exception as e:
        logger.warning(f"Failed with URL {url}: {e}")
        continue  # Try next URL
```

### Обработка дубликатов

```python
# При сохранении файла
sha256 = compute_sha256(file_path)
# БД имеет UNIQUE(sha256_hash) constraint
# Если дубликат - будет ошибка, которую обработает add_file_download()
```

### Обработка парсинга

```python
# Каждый парсер обёрнут в try-except
parse_result = parse_file(file_path)
if parse_result.get('error'):
    # Ошибка парсинга
    update_file_parsing(file_id, 'error', ...)
else:
    # Успешно спарсили
    update_file_parsing(file_id, 'parsed', ...)
```

## Производительность

### Оптимизации

1. **Кэширование товаров** - демон загружает в фоне каждые 120 сек
2. **Дедупликация** - используется SHA256, UNIQUE constraint в БД
3. **Многопоточность** - Flask threaded=True, background tasks
4. **Ленивый парсинг** - файлы парсятся при сохранении, результат кэшируется
5. **Ограничения размера** - preview только первые 5 страниц PDF, 5 листов Excel

### Масштабируемость

Система может масштабироваться на:
- 1000+ файлов (текущее ограничение RAM)
- 100+ endpoints для сканирования
- 50+ компаний/производителей
- 1000+ товаров в кэше

### Узкие места

- Интернет соединение - самое медленное (скачивание больших файлов)
- Парсинг больших PDF/Excel (но результат кэшируется)
- API rate limit (e-Ondiris может ограничить частоту запросов)

## Безопасность

### Текущие меры

- SQLite используется в памяти для кэша, на диске для постоянного хранилища
- Валидация имён файлов (удаляются опасные символы)
- Проверка расширений файлов перед парсингом
- Timeout 30 сек при скачивании
- Логирование всех операций

### Рекомендации

- В production использовать HTTPS для API
- Добавить authentication к endpoints
- Ограничить размер загружаемых файлов
- Использовать постоянное хранилище на защищенном диске
- Логировать все ошибки с детальной информацией

## Расширяемость

### Добавление нового парсера

```python
# В file_downloader.py
def parse_new_format(file_path):
    """Парсит новый формат"""
    try:
        # Логика парсинга
        return {
            'format': 'new_format',
            'data': {...}
        }
    except Exception as e:
        return {'error': str(e)}

# В parse_file()
def parse_file(file_path):
    _, ext = os.path.splitext(file_path)
    if ext == '.new':
        return parse_new_format(file_path)
    # ...
```

### Добавление новой сущности

```python
# Просто добавить в source_entity_type
'source_entity_type': 'my_new_entity'
# Система автоматически создаст папку и отследит
```

### Добавление новых endpoints

```python
# В file_discovery.py
def get_discover_endpoints():
    endpoints = [
        # ... существующие
        "my_new_endpoint",    # Автоматически будет сканироваться
    ]
    return endpoints
```

## Тестирование

### Ручное тестирование

```bash
# 1. Загрузить файл
curl -F "file=@test.pdf" -F "company=Test" \
  http://localhost:5000/api/files/upload

# 2. Получить список
curl http://localhost:5000/api/files

# 3. Просмотреть статистику
curl http://localhost:5000/api/files/stats

# 4. Синхронизировать файлы из API
curl "http://localhost:5000/api/files/sync?max_files=5"
```

### Проверка БД

```bash
sqlite3 products.db ".tables"
sqlite3 products.db "SELECT COUNT(*) FROM file_downloads;"
sqlite3 products.db "SELECT COUNT(*) FROM file_candidates;"
```

## Будущие улучшения

- [ ] Фоновый daemon для непрерывной синхронизации
- [ ] Полнотекстовый поиск по содержимому файлов
- [ ] Экспорт метаданных в CSV/JSON
- [ ] Улучшенный парсинг таблиц из PDF
- [ ] Распознавание текста (OCR) для изображений
- [ ] S3/облачное хранилище вместо локальных папок
- [ ] API авторизация и ролевой доступ
- [ ] WebSocket события о новых файлах
- [ ] Интеграция с Elasticsearch для поиска

## Версия

v1.0 - June 2026
