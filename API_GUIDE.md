# e-Ondiris Full API Access Guide

**Полная система доступа ко всем данным e-Ondiris API с поддержкой ЭЦП (EDS) и отслеживанием товаров**

---

## 🎯 Возможности

✅ **Публичные данные**: Доступ ко всем производителям и каталогу товаров  
✅ **ЭЦП/EDS доступ**: Защищённые данные с цифровой подписью  
✅ **Отслеживание товаров**: История, статусы, метаданные в БД  
✅ **Экспорт**: JSON/CSV форматы  
✅ **Агрессивный демон**: Фоновая синхронизация каждые 120 секунд  
✅ **Множественные методы доставки cookies**: 5 способов предоставить credentials  

---

## 🚀 Быстрый старт

### 1. Запуск сервера

```bash
cd /workspaces/-
python3 app.py
# Открыть http://localhost:5000
```

### 2. Установить ЭЦП cookies (выберите любой метод)

#### Метод 1: API POST (БЫСТРО)
```bash
curl -X POST http://localhost:5000/api/auth/cookies \
  -H "Content-Type: application/json" \
  -d '{
    "AUTH_SESSION_ID": "ваш_session_id",
    "KC_AUTH_SESSION_HASH": "ваш_hash",
    "KC_RESTART": "ваш_restart"
  }'
```

#### Метод 2: Переменная окружения (НАДЁЖНО)
```bash
export OND_AUTH_COOKIES="AUTH_SESSION_ID=...;KC_AUTH_SESSION_HASH=...;KC_RESTART=..."
python3 app.py
```

#### Метод 3: Файл `auth_cookies.json` (ПЕРСИСТЕНТНО)
```json
{
  "AUTH_SESSION_ID": "your_session_id",
  "KC_AUTH_SESSION_HASH": "your_hash",
  "KC_RESTART": "your_restart"
}
```

#### Метод 4: Web форма
- Откройте http://localhost:5000/all
- Вставьте cookies в форму "ЭЦП / авторизованные данные"

#### Метод 5: Netscape формат `.curl-cookies`
- Экспортируйте cookies из браузера
- Сохраните в файл `.curl-cookies` в корне app

---

## 📊 API Endpoints

### Информация о Cookie методах
```bash
GET /api/auth/setup
```
Полное руководство по всем 5 методам доставки cookies.

### Управление Cookies
```bash
# Получить статус текущих cookies
GET /api/auth/cookies

# Установить новые cookies
POST /api/auth/cookies
Body: {"AUTH_SESSION_ID": "...", "KC_AUTH_SESSION_HASH": "...", "KC_RESTART": "..."}

# Удалить cookies
DELETE /api/auth/cookies
```

### Отслеживание Товаров
```bash
# Поиск товаров в БД
GET /api/products/tracking?q=поисковое%20слово&limit=20

# Получить полную историю товара
GET /api/products/<product_code>

# Статистика БД
GET /api/db/stats
```

### Экспорт
```bash
# JSON формат (полный)
GET /api/export/products/full

# JSON формат (компактный)
GET /api/export/products?format=json

# CSV формат
GET /api/export/products?format=csv
```

### Web UI Маршруты
```
GET /              # Главная
GET /all           # Хаб с кэшем и cookie формой (POST)
GET /all/manufacturers     # Все производители
GET /all/catalog           # Весь каталог
GET /all/auth/manufacturers # С ЭЦП (если cookies установлены)
GET /all/auth/catalog       # С ЭЦП
GET /search                 # Поиск производителей
GET /search-front          # Поиск товаров
```

---

## 🔑 Как получить ЭЦП Cookies

1. Откройте https://idp.e-ondiris.gov.kz в браузере
2. Войдите используя ваш ЭЦП
3. Откройте DevTools (F12)
4. Перейдите в **Application** → **Cookies** → **https://idp.e-ondiris.gov.kz**
5. Найдите три cookies:
   - `AUTH_SESSION_ID`
   - `KC_AUTH_SESSION_HASH`
   - `KC_RESTART`
6. Скопируйте их значения
7. Используйте любой из 5 методов выше

---

## 📈 Примеры использования

### Получить все активные товары конкретной компании
```bash
curl "http://localhost:5000/api/products/tracking?company=Химфарм&limit=50"
```

### Получить историю товара
```bash
curl http://localhost:5000/api/products/5612355254472 | python3 -m json.tool
```

### Экспортировать в CSV
```bash
curl "http://localhost:5000/api/export/products?format=csv" > products.csv
```

### Подписаться на обновления (polling)
```bash
while true; do
  curl -s http://localhost:5000/api/db/stats | jq .stats.total_products
  sleep 120
done
```

---

## ⚙️ Архитектура

### Компоненты
- **app.py**: Flask сервер + REST API + Web UI
- **db_products.py**: SQLite хранилище товаров с historией
- **cache_worker()**: Демон (background thread) обновляющий каждые 120 сек
- **templates/**: Jinja2 UI для web доступа

### Поток данных
```
API e-ondiris.gov.kz
    ↓
cache_worker (daemon)
    ↓
SQLite DB (products.db)
    ↓
API endpoints / Web UI
```

### Расширяемость
- **Добавить новый API endpoint**: Создайте `@app.route()` в app.py
- **Расширить модель товара**: Обновите схему в db_products.py
- **Изменить интервал daemon**: Отредактируйте `CACHE_REFRESH_SECONDS = 120` в app.py
- **Добавить экспорт формат**: Расширьте логику в `/api/export/` endpoints

---

## 🔐 Безопасность

⚠️ **ВАЖНО**: 
- Никогда не коммитьте `auth_cookies.json` в git
- Используйте переменные окружения в production
- Cookies хранятся в памяти (session) или файле
- DELETE /api/auth/cookies очищает все stored credentials

---

## 📋 Кэширование

| Параметр | Значение |
|----------|----------|
| Интервал обновления | 120 сек |
| Retry интервал | 30 сек (на ошибку) |
| Exponential backoff | Да (макс 600 сек) |
| Max retries | 5 попыток |
| Лимит страниц | 10 по умолчанию |

---

## 🐛 Troubleshooting

### Cookies не работают
1. Проверьте статус: `curl http://localhost:5000/api/auth/cookies`
2. Cookies должны быть "enabled" в response
3. Тест: `curl http://localhost:5000/all/auth/catalog` (должно вернуть 200)

### Товары не загружаются
1. Проверьте: `curl http://localhost:5000/api/db/stats`
2. Дождитесь 10 сек для первого цикла daemon
3. Проверьте логи сервера на ошибки API

### Медленная загрузка
- API e-ondiris может быть медленным
- Daemon использует exponential backoff на ошибки
- Проверьте интернет соединение

---

## 📝 База данных

### Таблица `products`
- `id`, `product_code`, `product_name`, `company_name`
- `status`, `registry_inclusion_date`, `production_address`
- `production_capacity`, `localization_level`, `dvc_percent`
- `tnved_code`, `kpved_code`, `enstru_code`
- `first_seen`, `last_updated`

### Таблица `product_events`
- История изменений товаров с timestamps

---

## 🎬 Следующие шаги

1. **Production deployment**: Use gunicorn/uWSGI вместо Flask dev server
2. **Webhook notifications**: Добавить уведомления при изменениях товаров
3. **Advanced analytics**: Dashboard с трендами
4. **Rate limiting**: Защита от перегрузки API
5. **Caching layer**: Redis для ускорения запросов

---

**Версия**: 1.0  
**Последнее обновление**: 2026-05-28  
**Статус**: Production Ready ✅
