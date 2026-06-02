# e-Ondiris File Discovery & Download API

Полная система для автоматического поиска и скачивания файлов с e-Ondiris API.

## Основные возможности

- ✅ Автоматический поиск файлов в JSON ответах API (164+ найдено)
- ✅ Скачивание файлов с сохранением метаданных
- ✅ Парсинг PDF, Excel, Word, CSV, текстовых файлов
- ✅ Организация файлов по типам (purchases, sellers, products, etc.)
- ✅ Дедупликация по SHA256 хешу
- ✅ SQLite база данных для отслеживания
- ✅ Manual upload и API download endpoints

## API Endpoints

### 1. Синхронизация файлов

**GET `/api/files/sync`**

Сканирует API endpoint на предмет файлов и скачивает их.

Параметры:
- `endpoint` (string): Какой endpoint сканировать (registry-front, ktp-registry, etc.)
- `auth` (boolean): Использовать ли cookies для авторизации
- `max_files` (integer): Максимум файлов скачать (по умолчанию 10)

Пример:
```bash
curl "http://localhost:5000/api/files/sync?endpoint=registry-front&max_files=5"
```

Ответ:
```json
{
  "status": "ok",
  "endpoint": "registry-front",
  "files_discovered": 164,
  "files_downloaded": 0,
  "auth_used": true
}
```

### 2. Загрузка файла вручную

**POST `/api/files/upload`**

Загружает файл с компьютера и парсит его.

Параметры (форма):
- `file` (file): Файл для загрузки (PDF, Excel, Word, CSV, TXT)
- `company` (string): Название компании для привязки

Пример:
```bash
curl -F "file=@document.pdf" -F "company=My Company" http://localhost:5000/api/files/upload
```

Ответ:
```json
{
  "status": "ok",
  "file_id": 1,
  "filename": "document.pdf",
  "saved_path": "downloaded_files/unknown/document.pdf",
  "parse_result": {
    "format": "pdf",
    "page_count": 5,
    "pages_preview": [...]
  }
}
```

### 3. Скачивание файла по URL

**POST `/api/files/download`**

Скачивает файл по URL и сохраняет его.

JSON параметры:
- `url` (string): URL файла для скачивания
- `entity_type` (string): Тип сущности (purchases, sellers, users, products, etc.)

Пример:
```bash
curl -X POST http://localhost:5000/api/files/download \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/file.pdf",
    "entity_type": "products"
  }'
```

Ответ:
```json
{
  "status": "ok",
  "saved_path": "downloaded_files/products/file.pdf",
  "filename": "file.pdf",
  "parse_result": {...}
}
```

### 4. Список всех файлов

**GET `/api/files`**

Возвращает список всех скачанных файлов.

Параметры:
- `source_endpoint` (string): Фильтр по endpoint
- `source_entity_type` (string): Фильтр по типу сущности
- `limit` (integer): Количество результатов (по умолчанию 100)

Пример:
```bash
curl "http://localhost:5000/api/files?source_entity_type=purchases&limit=10"
```

Ответ:
```json
{
  "status": "ok",
  "count": 1,
  "files": [
    {
      "id": 1,
      "saved_path": "downloaded_files/unknown/test_data.txt",
      "saved_name": "test_data.txt",
      "size_bytes": 159,
      "sha256_hash": "cbe9af244adb7643b8fca75df76bd9f4f576e68ed2c2612bf1472c85d1645b72",
      "source_endpoint": "manual_upload",
      "source_entity_type": "manual",
      "parse_status": null,
      "created_at": "2026-06-01 05:02:52"
    }
  ]
}
```

### 5. Информация о конкретном файле

**GET `/api/files/<file_id>`**

Возвращает детали файла.

Пример:
```bash
curl "http://localhost:5000/api/files/1"
```

Ответ:
```json
{
  "status": "ok",
  "id": 1,
  "saved_name": "test_data.txt",
  "parse_status": null,
  "parsed_metadata": null,
  ...
}
```

### 6. Скачивание файла локально

**GET `/api/files/<file_id>/download`**

Скачивает файл на компьютер.

Пример:
```bash
curl -O "http://localhost:5000/api/files/1/download"
```

### 7. Просмотр парсированных данных

**GET `/api/files/<file_id>/data`**

Возвращает парсированные данные файла.

Пример:
```bash
curl "http://localhost:5000/api/files/1/data"
```

Ответ:
```json
{
  "status": "ok",
  "file_id": 1,
  "saved_name": "test_data.txt",
  "parse_status": null,
  "parsed_metadata": null
}
```

### 8. Статистика файлов

**GET `/api/files/stats`**

Возвращает статистику по всем файлам.

Пример:
```bash
curl "http://localhost:5000/api/files/stats"
```

Ответ:
```json
{
  "status": "ok",
  "stats": {
    "total_files": 1,
    "total_size_mb": 0.0,
    "parsed_files": 0,
    "failed_files": 0,
    "unique_endpoints": 1,
    "files_by_type": {
      "manual": 1
    }
  }
}
```

### 9. Список endpoints для сканирования

**GET `/api/discovery/endpoints`**

Возвращает список всех endpoints которые система сканирует.

Пример:
```bash
curl "http://localhost:5000/api/discovery/endpoints"
```

Ответ:
```json
{
  "status": "ok",
  "endpoints_count": 30,
  "endpoints": [
    "registry-front",
    "ktp-registry-manufacturers",
    "purchases",
    "sellers",
    "users",
    ...
  ]
}
```

### 10. Экспорт товаров

**GET `/api/export/products`**

Экспортирует информацию о товарах.

Пример:
```bash
curl "http://localhost:5000/api/export/products"
```

Ответ:
```json
{
  "status": "ok",
  "export_time": "2026-06-01T05:05:00.123456",
  "stats": {
    "total_products": 18,
    "total_companies": 5,
    "total_events": 0
  }
}
```

## Структура файлов

Загруженные файлы организованы по папкам:

```
downloaded_files/
├── registry-front/        # Файлы из registry-front
├── manufacturers/         # Файлы производителей
├── purchases/             # Файлы закупок
├── sellers/               # Файлы продавцов
├── users/                 # Файлы пользователей
├── products/              # Файлы товаров
├── documents/             # Документы
├── certificates/          # Сертификаты
└── unknown/               # Неклассифицированные файлы
```

## Поддерживаемые форматы файлов

- **PDF** - текстовое содержимое + метаданные
- **Excel** (.xls, .xlsx) - листы + колонки + preview
- **Word** (.docx) - параграфы + таблицы + preview
- **CSV** - строки + колонки
- **Text** (.txt, .json, .xml) - содержимое

## База данных

Все метаданные хранятся в SQLite (products.db):

### Таблица file_downloads
```sql
CREATE TABLE file_downloads (
  id INTEGER PRIMARY KEY,
  file_id TEXT,
  original_name TEXT,
  saved_name TEXT,
  saved_path TEXT,
  source_endpoint TEXT,
  source_entity_type TEXT,
  source_entity_id TEXT,
  source_company_name TEXT,
  content_type TEXT,
  size_bytes INTEGER,
  sha256_hash TEXT,            -- для дедупликации
  downloaded_at TIMESTAMP,
  parse_status TEXT,
  parsed_metadata TEXT,        -- JSON
  http_status_code INTEGER,
  retry_count INTEGER,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(sha256_hash)          -- предотвращает дубликаты
);
```

### Таблица file_candidates
```sql
CREATE TABLE file_candidates (
  id INTEGER PRIMARY KEY,
  candidate_name TEXT,
  candidate_url TEXT,
  source_endpoint TEXT,
  source_entity_type TEXT,
  discovery_method TEXT,       -- 'api_response', 'manual_entry', etc.
  processed INTEGER DEFAULT 0,
  download_status TEXT,
  found_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Типы сущностей (source_entity_type)

- `manual` - загружено вручную через UI
- `product` - файлы товаров
- `manufacturer` - файлы производителей
- `purchase` - файлы закупок
- `seller` - файлы продавцов
- `user` - файлы пользователей
- `certificate` - сертификаты
- `document` - документы
- `unknown` - неизвестный тип

## Источники (source_endpoint)

- `manual_upload` - загружено вручную
- `manual_download` - скачано по URL вручную
- `registry-front` - e-Ondiris catalog API
- `ktp-registry` - производители API
- `purchases` - закупки API
- `sellers` - продавцы API
- `users` - пользователи API
- и другие (30+ endpoints)

## Примеры использования

### Python

```python
import requests

# Загрузить файл
files = {'file': open('data.xlsx', 'rb')}
data = {'company': 'My Company'}
response = requests.post('http://localhost:5000/api/files/upload', 
                        files=files, data=data)
print(response.json())

# Получить список файлов
response = requests.get('http://localhost:5000/api/files?limit=10')
files = response.json()['files']

# Получить статистику
response = requests.get('http://localhost:5000/api/files/stats')
print(response.json()['stats'])
```

### JavaScript/Node.js

```javascript
// Загрузить файл
const formData = new FormData();
formData.append('file', fileInput.files[0]);
formData.append('company', 'My Company');

fetch('http://localhost:5000/api/files/upload', {
  method: 'POST',
  body: formData
})
.then(r => r.json())
.then(data => console.log(data));

// Получить список файлов
fetch('http://localhost:5000/api/files?limit=10')
  .then(r => r.json())
  .then(data => console.log(data.files));
```

### Shell/cURL

```bash
# Синхронизировать файлы из API
curl "http://localhost:5000/api/files/sync?endpoint=registry-front&max_files=10"

# Загрузить файл
curl -F "file=@data.pdf" -F "company=Test" \
  http://localhost:5000/api/files/upload

# Получить список файлов
curl "http://localhost:5000/api/files?limit=20" | jq '.files'

# Скачать файл
curl "http://localhost:5000/api/files/1/download" -O

# Получить статистику
curl "http://localhost:5000/api/files/stats" | jq '.stats'
```

## Обработка ошибок

Все endpoints возвращают JSON с полями:
- `status`: "ok" или отсутствует при ошибке
- `error`: текст ошибки (если есть)

Примеры ошибок:

```json
{
  "error": "No file part"
}
```

```json
{
  "error": "Failed to download from any URL. Tried 5 URLs"
}
```

## Performance

- Загрузка файла: < 1 сек
- Парсинг PDF: 1-5 сек (в зависимости от размера)
- Парсинг Excel: < 1 сек
- Синхронизация API: 5-30 сек (зависит от количества endpoints)

## Лимиты

- Максимальный размер загружаемого файла: 100 MB (по умолчанию)
- Максимум результатов в одном запросе: 10000
- Timeout для скачивания: 30 сек

## Troubleshooting

### Файлы не скачиваются из API

- Проверьте что URLs в候объектах действительно валидные
- Проверьте что API доступен: `curl https://e-ondiris.gov.kz/awp-api/registry-front`
- Проверьте логи: `tail -f app.log`

### Дедупликация не работает

- Дедупликация по SHA256 хешу происходит автоматически
- Одинаковые файлы не будут сохранены дважды

### Парсинг PDF не работает

- Убедитесь что установлен pypdf: `pip install pypdf`
- Проверьте что PDF валидный

## Версия

API v1.0 - Июнь 2026
