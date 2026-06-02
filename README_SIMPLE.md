# e-Ondiris Product Catalog - УПРОЩЁННАЯ ВЕРСИЯ

**Просто выбирайте компанию и смотрите её товары. Никаких ЭЦП!**

## 🎯 Что это?

Приложение для просмотра товаров из базы данных e-Ondiris:
- ✅ Выбор компании из dropdown'а
- ✅ Просмотр товаров компании  
- ✅ Поиск по названию
- ✅ Экспорт в JSON/CSV
- ✅ API endpoints для программного доступа

## 🚀 Быстрый старт

```bash
# Запустить сервер
python3 app.py

# Открыть в браузере
http://localhost:5000/all
```

## 💻 Как использовать

### Web UI (самое простое)
1. Откройте http://localhost:5000/all
2. Выберите компанию из dropdown'а
3. Вы видите все товары этой компании
4. Всё!

### API endpoints

**Получить список всех компаний:**
```bash
curl http://localhost:5000/api/companies
```

**Получить товары конкретной компании:**
```bash
curl "http://localhost:5000/api/company/Название%20компании/products?limit=100"
```

**Поиск товаров:**
```bash
curl "http://localhost:5000/api/products/tracking?q=платок&limit=50"
```

**Получить всю информацию о товаре:**
```bash
curl http://localhost:5000/api/products/1585486473712
```

**Статистика БД:**
```bash
curl http://localhost:5000/api/db/stats
```

**Экспортировать товары:**
```bash
# JSON
curl http://localhost:5000/api/export/products > products.json

# CSV
curl "http://localhost:5000/api/export/products?format=csv" > products.csv
```

## 📋 Структура

```
/workspaces/-/
├── app.py                  # Flask сервер + API
├── db_products.py          # SQLite база
├── products.db             # Data (создаётся автоматически)
├── templates/
│   ├── companies.html      # UI для выбора компании
│   ├── index.html
│   └── ...
└── static/
    └── style.css
```

## 🔄 Фоновая загрузка

Демон автоматически:
- Загружает товары каждые 120 секунд
- Сохраняет в SQLite БД
- При ошибке автоматически retry'ит
- Может работать 24/7

## 📊 Возможности

| Возможность | Статус |
|---|---|
| Выбор компании | ✅ |
| Список товаров | ✅ |
| Поиск | ✅ |
| История товаров | ✅ |
| Экспорт JSON | ✅ |
| Экспорт CSV | ✅ |
| API endpoints | ✅ |
| Web UI | ✅ |
| ЭЦП/Авторизация | ❌ (не нужна!) |

## 🔧 Конфигурация

В `app.py`:
```python
CACHE_REFRESH_SECONDS = 120  # Интервал обновления (сек)
CACHE_RETRY_SECONDS = 30     # Интервал retry на ошибку
CACHE_PAGE_LIMIT = 200       # Товаров за раз
```

## 🐛 Troubleshooting

**Компании не появляются:**
- Дождитесь 10 сек после старта (daemon загружает данные)
- Проверьте: `curl http://localhost:5000/api/db/stats`

**API возвращает 0 товаров:**
- Компания может быть с другим именем
- Проверьте точное написание: `http://localhost:5000/api/companies`

**Медленная загрузка:**
- API e-ondiris может быть медленным
- Обновления кэша идут в фоне, UI реагирует быстро

## 📝 Примеры curl

```bash
# Все компании
curl http://localhost:5000/api/companies | jq

# Товары компании GLASMAN (надо URL-encode пробелы)
curl "http://localhost:5000/api/company/Товарищество%20с%20ограниченной%20ответственностью%22GLASMAN%22/products"

# Поиск по названию
curl "http://localhost:5000/api/products/tracking?q=платок"

# Скачать CSV
curl "http://localhost:5000/api/export/products?format=csv" -o products.csv
```

## 🎉 Вот и всё!

Это всё что нужно. Просто выбираете компанию и смотрите товары. Никакой сложности!

---

**Версия**: 2.0 (Упрощённая)  
**Без ЭЦП**: ✅  
**Статус**: Ready to use
