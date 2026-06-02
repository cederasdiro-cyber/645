from flask import Flask, render_template, request, send_file, jsonify, abort
import requests
import json
import threading
import time
import os
import sqlite3
import csv
import io
from datetime import datetime
from db_products import (
    init_db,
    add_or_update_product,
    add_product_event,
    get_product_history,
    search_products,
    get_stats,
    export_to_json,
)
from db_file_downloads import (
    init_file_downloads_tables,
    add_file_download,
    add_file_candidate,
    update_file_parsing,
    get_downloaded_files,
    get_file_by_hash,
    get_file_stats,
    register_endpoint_discovery,
)
from file_discovery import (
    find_file_candidates_recursive,
    normalize_file_candidate,
    build_download_urls,
    get_discover_endpoints,
    is_interesting_file,
)
from file_downloader import (
    save_file,
    parse_file,
    DOWNLOADS_BASE,
)

app = Flask(__name__)
app.config.from_mapping(
    TEMPLATES_AUTO_RELOAD=True,
    SEND_FILE_MAX_AGE_DEFAULT=0,
)
API_BASE = "https://e-ondiris.gov.kz/awp-api"
DEFAULT_LIMIT = 100

# Инициализируем БД
init_db()
init_file_downloads_tables()

SEARCH_FIELDS = [
    "search",
    "registryType",
    "bin",
    "companyName",
    "oked",
    "region",
    "address",
    "productName",
    "tnved",
    "kpved",
    "enstru",
    "agsk",
    "docNumber",
    "docValidFrom",
    "docValidTo",
    "ntin",
    "capacity",
]

SEARCH_FIELDS_FRONT = [
    "bin_iin",
    "company_name",
    "oked_codes",
    "region_kato",
    "production_address",
    "product_name",
    "tnved_code_10",
    "kpved_code",
    "enstru_code",
    "registration_number",
]

session = requests.Session()
session.headers.update({"User-Agent": "e-ondiris-scraper/1.0"})

cache = {
    "catalog": None,
    "updated_at": None,
    "last_duration": None,
    "last_error": None,
}
cache_lock = threading.Lock()
CACHE_PAGE_LIMIT = 200
CACHE_REFRESH_SECONDS = 120
CACHE_RETRY_SECONDS = 30
CACHE_MIN_SLEEP = 10
cache_thread = None
PROGRESS_FILE = ".sync_progress"


def get_all_companies():
    """Получить уникальный список компаний из БД"""
    try:
        conn = sqlite3.connect("products.db")
        c = conn.cursor()
        c.execute("SELECT DISTINCT company_name FROM products WHERE company_name IS NOT NULL ORDER BY company_name")
        companies = [row[0] for row in c.fetchall()]
        conn.close()
        return companies
    except Exception as e:
        app.logger.error(f"Error getting companies: {e}")
        return []


def get_company_products(company_name, limit=100):
    """Получить товары конкретной компании"""
    try:
        from db_products import search_products
        return search_products(company=company_name, limit=limit)
    except Exception as e:
        app.logger.error(f"Error getting company products: {e}")
        return []


def save_sync_progress(page, total):
    """Сохраняет прогресс синхронизации для resume"""
    try:
        with open(PROGRESS_FILE, 'w') as f:
            json.dump({"page": page, "total": total, "timestamp": time.time()}, f)
    except Exception:
        pass


def load_sync_progress():
    """Загружает прогресс синхронизации"""
    try:
        if os.path.exists(PROGRESS_FILE):
            with open(PROGRESS_FILE, 'r') as f:
                return json.load(f)
    except Exception:
        pass
    return {"page": 1, "total": 0}


def list_repo_files(root_dir="."):
    """Собрать список файлов проекта в реальном времени"""
    root = os.path.abspath(root_dir)
    repo_files = []

    for dirpath, dirnames, filenames in os.walk(root):
        if ".git" in dirpath.split(os.sep):
            continue

        rel_dir = os.path.relpath(dirpath, root)
        for name in sorted(filenames):
            full_path = os.path.join(dirpath, name)
            if ".git" in full_path.split(os.sep):
                continue
            try:
                stats = os.stat(full_path)
            except OSError:
                continue

            repo_files.append({
                "path": os.path.join(rel_dir, name) if rel_dir != "." else name,
                "size": stats.st_size,
                "mtime": datetime.fromtimestamp(stats.st_mtime).isoformat(),
            })
    return repo_files


def fetch_registry(page=1, limit=DEFAULT_LIMIT, auth=False, auth_cookies=None, **filters):
    params = {"page": page, "limit": limit}
    for key in SEARCH_FIELDS:
        value = filters.get(key)
        if value:
            text = value.strip()
            if text:
                params[key] = text

    cookies = None
    if auth:
        cookies = auth_cookies or {}

    response = session.get(
        f"{API_BASE}/ktp-registry-manufacturers",
        params=params,
        timeout=30,
        cookies=cookies,
    )
    response.raise_for_status()
    return response.json()


def fetch_registry_front(page=1, limit=DEFAULT_LIMIT, auth=False, auth_cookies=None, **filters):
    params = {"page": page, "limit": limit}
    for key in SEARCH_FIELDS_FRONT:
        value = filters.get(key)
        if value:
            text = value.strip()
            if text:
                params[key] = text

    cookies = None
    if auth:
        cookies = auth_cookies or {}

    response = session.get(
        f"{API_BASE}/registry-front",
        params=params,
        timeout=30,
        cookies=cookies,
    )
    response.raise_for_status()
    return response.json()


def stream_all_registry(limit=200, **filters):
    page = 1
    while True:
        data = fetch_registry(page=page, limit=limit, **filters)
        yield data
        meta = data.get("meta", {})
        if not meta.get("hasNextPage"):
            break
        page += 1


def stream_all_registry_front(limit=200, **filters):
    page = 1
    while True:
        data = fetch_registry_front(page=page, limit=limit, **filters)
        yield data
        meta = data.get("meta", {})
        if not meta.get("hasNextPage"):
            break
        page += 1


def fetch_all_registry(limit=200, **filters):
    all_items = []
    last_meta = {}
    for page_data in stream_all_registry(limit=limit, **filters):
        all_items.extend(page_data.get("data", []))
        last_meta = page_data.get("meta", {})
    return {"data": all_items, "meta": last_meta}


def fetch_all_registry_front(limit=200, **filters):
    all_items = []
    last_meta = {}
    for page_data in stream_all_registry_front(limit=limit, **filters):
        all_items.extend(page_data.get("data", []))
        last_meta = page_data.get("meta", {})
    return {"data": all_items, "meta": last_meta}


def cache_worker():
    """Демон для загрузки публичных товаров в БД"""
    retry_count = 0
    max_retries = 5
    base_retry_seconds = CACHE_RETRY_SECONDS
    
    while True:
        start_time = time.time()
        
        try:
            # Загружаем только первую страницу публичных товаров для демонстрации
            app.logger.info("Cache worker: starting fetch from public API...")
            catalog = fetch_registry_front(page=1, limit=10)
            elapsed = time.time() - start_time
            
            app.logger.info(f"Cache worker: fetched {len(catalog.get('data', []))} catalog items in {elapsed:.1f}s")
            
            # Обогащаем БД товарами из API
            if isinstance(catalog, dict) and catalog.get("data"):
                for product in catalog.get("data", []):
                    try:
                        add_or_update_product({
                            "product_code": product.get("product_code", "unknown"),
                            "product_name": product.get("product_name"),
                            "company_name": product.get("company_name"),
                            "registration_number": product.get("registration_number"),
                            "status": "active" if product.get("is_active") else "inactive",
                            "registry_inclusion_date": product.get("registry_inclusion_date"),
                            "production_address": product.get("production_address"),
                            "production_capacity": product.get("production_capacity"),
                            "localization_level": product.get("localization_level"),
                            "dvc_percent": product.get("dvc_percent"),
                            "tnved_code": product.get("tnved_code_10"),
                            "kpved_code": product.get("kpved_code"),
                            "enstru_code": product.get("enstru_code"),
                        })
                    except Exception as e:
                        app.logger.error(f"Failed to enrich product: {e}")
            
            with cache_lock:
                cache["catalog"] = catalog
                cache["updated_at"] = time.time()
                cache["last_duration"] = elapsed
                cache["last_error"] = None
            
            retry_count = 0
            app.logger.info(f"Public cache refreshed successfully in {elapsed:.1f}s")
            
            sleep_seconds = max(CACHE_MIN_SLEEP, CACHE_REFRESH_SECONDS - elapsed)
            
        except Exception as exc:
            elapsed = time.time() - start_time
            retry_count += 1
            retry_wait = min(base_retry_seconds * (2 ** retry_count), 600)
            
            with cache_lock:
                cache["last_error"] = str(exc)
                cache["last_duration"] = elapsed
            
            app.logger.exception(f"Cache worker failed (attempt {retry_count}/{max_retries}), retry in {retry_wait}s")
            
            if retry_count >= max_retries:
                retry_count = 0
                sleep_seconds = CACHE_RETRY_SECONDS
            else:
                sleep_seconds = retry_wait
        
        time.sleep(sleep_seconds)


def sync_files_from_response(response_data, endpoint_name, entity_type=None):
    """Находит и добавляет файлы из JSON ответа API в очередь"""
    try:
        candidates = find_file_candidates_recursive(
            response_data,
            source_context={'endpoint': endpoint_name, 'entity_type': entity_type}
        )
        
        count = 0
        for candidate in candidates:
            if candidate.get('name') or candidate.get('url'):
                file_id = add_file_candidate({
                    'name': candidate.get('name'),
                    'url': candidate.get('url'),
                    'source_endpoint': endpoint_name,
                    'source_entity_type': entity_type,
                    'raw_data': candidate,
                    'discovery_method': 'api_response'
                })
                if file_id:
                    count += 1
        
        return count
    except Exception as e:
        app.logger.error(f"Error processing files from {endpoint_name}: {e}")
        return 0


def download_file_candidate(candidate_data, session=None, auth_cookies=None):
    """Скачивает один кандидат файла"""
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": "e-ondiris-file-downloader/1.0"})
    
    try:
        # Формируем URL-ы для попыток скачивания
        urls = build_download_urls(candidate_data)
        
        if not urls:
            return {'error': 'No download URLs found'}
        
        # Пытаемся скачать
        for url in urls:
            try:
                app.logger.info(f"Trying to download: {url}")
                
                response = session.get(
                    url,
                    timeout=30,
                    cookies=auth_cookies,
                    verify=False  # Для тестирования
                )
                
                if response.status_code == 200:
                    # Проверяем размер
                    size = len(response.content)
                    if size < 10:  # Слишком маленький файл - скорее всего ошибка
                        continue
                    
                    # Сохраняем файл
                    filename = candidate_data.get('name') or 'downloaded_file'
                    save_result = save_file(
                        response.content,
                        filename,
                        entity_type=candidate_data.get('source_entity_type'),
                        original_url=url
                    )
                    
                    if save_result.get('saved'):
                        # Добавляем в БД
                        add_file_download({
                            'file_id': candidate_data.get('id'),
                            'original_name': filename,
                            'saved_name': save_result.get('saved_name'),
                            'saved_path': save_result.get('saved_path'),
                            'source_endpoint': candidate_data.get('source_endpoint'),
                            'source_entity_type': candidate_data.get('source_entity_type'),
                            'source_entity_id': candidate_data.get('source_entity_id'),
                            'download_url': url,
                            'content_type': response.headers.get('content-type'),
                            'size_bytes': size,
                            'sha256_hash': save_result.get('sha256_hash'),
                            'auth_used': auth_cookies is not None,
                            'http_status_code': 200
                        })
                        
                        # Парсим файл (если нужно)
                        if save_result.get('parse_result'):
                            update_file_parsing(
                                save_result.get('id'),
                                'parsed' if not save_result['parse_result'].get('error') else 'error',
                                parsed_metadata=save_result.get('parse_result')
                            )
                        
                        return {'downloaded': True, 'url': url, **save_result}
                    
            except Exception as e:
                app.logger.warning(f"Failed with URL {url}: {e}")
                continue
        
        return {'error': f'Failed to download from any URL. Tried {len(urls)} URLs'}
    
    except Exception as e:
        app.logger.error(f"Error downloading file candidate: {e}")
        return {'error': str(e)}


def start_cache_daemon():
    global cache_thread
    if cache_thread is not None:
        return
    cache_thread = threading.Thread(target=cache_worker, daemon=True)
    cache_thread.start()
    app.logger.info("Cache daemon started")


@app.before_request
def activate_cache_daemon():
    start_cache_daemon()


start_cache_daemon()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/all", methods=["GET", "POST"])
def all_data():
    selected_company = request.args.get("company")
    companies = get_all_companies()
    company_products = []
    stats = get_stats()
    
    if selected_company:
        company_products = get_company_products(selected_company, limit=50)
    
    with cache_lock:
        catalog = cache.get("catalog")
        updated_at = cache.get("updated_at")
        last_error = cache.get("last_error")
    
    if updated_at:
        updated_at = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(updated_at))
    
    return render_template(
        "companies.html",
        companies=companies,
        selected_company=selected_company,
        company_products=company_products,
        catalog=catalog,
        updated_at=updated_at,
        last_error=last_error,
        stats=stats,
    )



@app.route("/search")
def search():
    filters = {key: request.args.get(key, "") for key in SEARCH_FIELDS if request.args.get(key)}
    page = int(request.args.get("page", 1))
    limit = int(request.args.get("limit", 20))
    result = fetch_registry(page=page, limit=limit, **filters)
    return render_template(
        "search.html",
        result=result,
        filters=filters,
        page=page,
        limit=limit,
        dataset="manufacturers",
    )


@app.route("/search-front")
def search_front():
    filters = {key: request.args.get(key, "") for key in SEARCH_FIELDS_FRONT if request.args.get(key)}
    page = int(request.args.get("page", 1))
    limit = int(request.args.get("limit", 20))
    result = fetch_registry_front(page=page, limit=limit, **filters)
    return render_template(
        "search_front.html",
        result=result,
        filters=filters,
        page=page,
        limit=limit,
        dataset="registry-front",
    )


@app.route("/repo")
def repo_page():
    """Страница просмотра файлов проекта в реальном времени"""
    return render_template("repo.html")


@app.route("/api/repo/files", methods=["GET"])
def api_repo_files():
    """API для списка файлов проекта"""
    repo_files = list_repo_files()
    return jsonify({
        "status": "ok",
        "count": len(repo_files),
        "files": repo_files,
    })


@app.route("/repo/raw/<path:filename>")
def repo_raw(filename):
    """Скачать или просмотреть файл из корня проекта"""
    root = os.path.abspath(".")
    full_path = os.path.abspath(os.path.join(root, filename))
    if not full_path.startswith(root) or ".git" in full_path.split(os.sep):
        abort(404)
    return send_file(full_path, as_attachment=False)


@app.route("/files")
def files_page():
    """Страница для просмотра загруженных файлов"""
    return render_template("files.html")


@app.route("/upload")
def upload_page():
    """Страница для загрузки файлов"""
    return render_template("upload.html")


@app.route("/api/companies", methods=["GET"])
def api_companies():
    """Получить список всех компаний"""
    companies = get_all_companies()
    return jsonify({
        "status": "ok",
        "count": len(companies),
        "companies": companies
    })


@app.route("/api/company/<company_name>/products", methods=["GET"])
def api_company_products(company_name):
    """Получить товары конкретной компании"""
    limit = request.args.get("limit", 100, type=int)
    products = get_company_products(company_name, limit=limit)
    return jsonify({
        "status": "ok",
        "company": company_name,
        "count": len(products),
        "products": products
    })


@app.route("/api/auth/setup", methods=["GET"])
def api_auth_setup():
    """Comprehensive guide for all 5 cookie delivery methods."""
    return jsonify({
        "title": "ЭЦП Authentication Setup Guide",
        "description": "5 methods to provide AUTH cookies to access authenticated product data",
        "methods": [
            {
                "order": 1,
                "name": "In-Memory Store (API POST)",
                "priority": "HIGHEST",
                "steps": [
                    "POST /api/auth/cookies with JSON body",
                    "Body: {\"AUTH_SESSION_ID\": \"...\", \"KC_AUTH_SESSION_HASH\": \"...\", \"KC_RESTART\": \"...\"}"
                ],
                "example": {
                    "method": "POST",
                    "url": "/api/auth/cookies",
                    "headers": {"Content-Type": "application/json"},
                    "body": {
                        "AUTH_SESSION_ID": "your_session_id",
                        "KC_AUTH_SESSION_HASH": "your_hash",
                        "KC_RESTART": "your_restart"
                    }
                },
                "pros": ["Immediate effect", "No file I/O", "Programmatic"],
                "cons": ["Lost on restart"]
            },
            {
                "order": 2,
                "name": "auth_cookies.json File",
                "priority": "HIGH",
                "steps": [
                    "Create file 'auth_cookies.json' in app root",
                    "Content: {\"AUTH_SESSION_ID\": \"...\", \"KC_AUTH_SESSION_HASH\": \"...\", \"KC_RESTART\": \"...\"}"
                ],
                "file_path": "auth_cookies.json",
                "file_example": {
                    "AUTH_SESSION_ID": "your_session_id",
                    "KC_AUTH_SESSION_HASH": "your_hash",
                    "KC_RESTART": "your_restart"
                },
                "pros": ["Persistent", "Simple JSON", "App loads on startup"],
                "cons": ["File management needed"]
            },
            {
                "order": 3,
                "name": "OND_AUTH_COOKIES Environment Variable",
                "priority": "HIGH",
                "steps": [
                    "Set environment variable OND_AUTH_COOKIES",
                    "Format: AUTH_SESSION_ID=...;KC_AUTH_SESSION_HASH=...;KC_RESTART=..."
                ],
                "example": "export OND_AUTH_COOKIES=\"AUTH_SESSION_ID=abc123;KC_AUTH_SESSION_HASH=def456;KC_RESTART=ghi789\"",
                "pros": ["Secure (not in files)", "Shell/container-friendly", "Reload on env change"],
                "cons": ["Requires app restart", "Shell escaping needed"]
            },
            {
                "order": 4,
                "name": ".curl-cookies Netscape Format File",
                "priority": "MEDIUM",
                "steps": [
                    "Export cookies from browser DevTools as Netscape format",
                    "Save to .curl-cookies in app root",
                    "App reads on startup"
                ],
                "file_path": ".curl-cookies",
                "file_format": "Netscape HTTP Cookie File (exported from browser)",
                "example": "# Netscape HTTP Cookie File\n.e-ondiris.gov.kz\\tTRUE\\t/\\tTRUE\\t0\\tAUTH_SESSION_ID\\tvalue1\n.e-ondiris.gov.kz\\tTRUE\\t/\\tTRUE\\t0\\tKC_AUTH_SESSION_HASH\\tvalue2",
                "pros": ["Browser export ready", "Standard format"],
                "cons": ["File parsing required", "Less precise"]
            },
            {
                "order": 5,
                "name": "Web Form POST /all",
                "priority": "MEDIUM",
                "steps": [
                    "Visit http://localhost:5000/all",
                    "Find 'ЭЦП / авторизованные данные' section",
                    "Paste cookie string in form field",
                    "Click submit"
                ],
                "cookie_format": "AUTH_SESSION_ID=...;KC_AUTH_SESSION_HASH=...;KC_RESTART=...",
                "pros": ["No file/env setup", "UI-friendly", "Immediate"],
                "cons": ["Manual, session-only"],
                "note": "Cookies stored in memory; lost on restart. Use other methods for persistence."
            }
        ],
        "how_to_get_cookies": {
            "step1": "Open https://idp.e-ondiris.gov.kz in browser",
            "step2": "Login with your ЭЦП",
            "step3": "Open DevTools (F12) → Application/Storage → Cookies",
            "step4": "Find AUTH_SESSION_ID, KC_AUTH_SESSION_HASH, KC_RESTART",
            "step5": "Copy their values",
            "step6": "Use one of 5 methods above to provide to app"
        },
        "test_api": {
            "url": "GET /all/auth/catalog",
            "description": "If returns 200 with data, cookies are valid",
            "note": "If returns 400, cookies not loaded or invalid"
        }
    })


@app.route("/api/products/tracking", methods=["GET"])
def api_products_tracking():
    """Enriched product tracking data with history from DB."""
    query = request.args.get("q")
    status_filter = request.args.get("status")
    company_filter = request.args.get("company")
    limit = request.args.get("limit", 100, type=int)
    
    # Search products in DB
    products = search_products(
        query=query,
        status=status_filter,
        company=company_filter,
        limit=limit
    )
    
    return jsonify({
        "status": "ok",
        "count": len(products),
        "query": {
            "q": query,
            "status": status_filter,
            "company": company_filter,
            "limit": limit
        },
        "products": products,
        "db_stats": get_stats()
    })


@app.route("/api/products/<product_code>", methods=["GET"])
def api_product_detail(product_code):
    """Get full product history and details."""
    history = get_product_history(product_code)
    if not history:
        return jsonify({"error": "Product not found"}), 404
    
    return jsonify({
        "status": "ok",
        "product": history["product"],
        "history": history["history"]
    })


@app.route("/api/db/stats", methods=["GET"])
def api_db_stats():
    """Database statistics and info."""
    return jsonify({
        "status": "ok",
        "stats": get_stats()
    })


@app.route("/api/export/products/full", methods=["GET"])
def api_export_products_full():
    """Export all products with full history as JSON."""
    products = export_to_json("full")
    return jsonify({
        "status": "ok",
        "count": len(products),
        "products": products
    })


# ==================== FILE MANAGEMENT ENDPOINTS ====================

@app.route("/api/files/upload", methods=["POST"])
def api_upload_file():
    """Загрузить файл вручную (Excel, PDF, CSV и т.д.)"""
    try:
        if "file" not in request.files:
            return jsonify({"error": "No file part"}), 400
        
        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "No selected file"}), 400
        
        company_name = request.form.get("company", "Unknown")
        file_content = file.read()
        
        # Сохраняем файл через новый модуль
        save_result = save_file(
            file_content,
            file.filename,
            entity_type=company_name,
            original_url=None
        )
        
        if not save_result.get('saved'):
            return jsonify({"error": save_result.get('error', 'Failed to save file')}), 400
        
        # Добавляем в БД
        file_id = add_file_download({
            'original_name': file.filename,
            'saved_name': save_result.get('saved_name'),
            'saved_path': save_result.get('saved_path'),
            'source_endpoint': 'manual_upload',
            'source_entity_type': 'manual',
            'source_company_name': company_name,
            'content_type': file.content_type,
            'size_bytes': save_result.get('size_bytes'),
            'sha256_hash': save_result.get('sha256_hash'),
            'parse_status': 'pending' if save_result.get('parse_result') else 'error',
            'parsed_metadata': save_result.get('parse_result')
        })
        
        return jsonify({
            "status": "ok",
            "file_id": file_id,
            "filename": file.filename,
            "saved_path": save_result.get('saved_path'),
            "parse_result": save_result.get('parse_result'),
            "message": "File uploaded successfully"
        }), 201
    
    except Exception as e:
        app.logger.error(f"Upload error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/files/sync", methods=["GET"])
def api_sync_files():
    """Синхронизирует файлы с API e-Ondiris"""
    try:
        endpoint = request.args.get('endpoint', 'registry-front')
        auth = request.args.get('auth', 'true').lower() == 'true'
        max_files = request.args.get('max_files', 10, type=int)
        
        session = requests.Session()
        session.headers.update({"User-Agent": "e-ondiris-file-downloader/1.0"})
        
        # Загружаем cookies, если нужны
        auth_cookies = {}
        if auth:
            # TODO: load_auth_cookies()
            pass
        
        # Сканируем endpoint
        sync_count = 0
        download_count = 0
        
        for page in range(1, 4):
            try:
                # Получаем данные
                if endpoint == 'registry-front':
                    data = fetch_registry_front(page=page, limit=10)
                else:
                    data = fetch_registry(page=page, limit=10)
                
                # Ищем файлы
                count = sync_files_from_response(data, endpoint, 'product')
                sync_count += count
                
                # Скачиваем несколько найденных файлов
                from db_file_downloads import get_file_candidates, mark_candidate_processed
                candidates = get_file_candidates(processed=False, limit=5)
                
                for candidate in candidates[:max_files - download_count]:
                    result = download_file_candidate(candidate, session, auth_cookies if auth else None)
                    if result.get('downloaded'):
                        download_count += 1
                        mark_candidate_processed(candidate['id'])
            
            except Exception as e:
                app.logger.warning(f"Error syncing page {page}: {e}")
                continue
        
        return jsonify({
            "status": "ok",
            "endpoint": endpoint,
            "files_discovered": sync_count,
            "files_downloaded": download_count,
            "auth_used": auth
        }), 200
    
    except Exception as e:
        app.logger.error(f"Sync error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/files/download", methods=["POST"])
def api_download_file():
    """Скачать файл по URL с e-Ondiris или другого источника"""
    try:
        data = request.get_json()
        file_url = data.get("url")
        entity_type = data.get("entity_type", "unknown")
        
        if not file_url:
            return jsonify({"error": "No URL provided"}), 400
        
        # Скачиваем файл
        session = requests.Session()
        response = session.get(file_url, timeout=30, verify=False)
        response.raise_for_status()
        
        # Сохраняем
        filename = file_url.split("/")[-1] or "downloaded_file"
        save_result = save_file(
            response.content,
            filename,
            entity_type=entity_type,
            original_url=file_url
        )
        
        if save_result.get('saved'):
            # Добавляем в БД
            add_file_download({
                'original_name': filename,
                'saved_name': save_result.get('saved_name'),
                'saved_path': save_result.get('saved_path'),
                'source_endpoint': 'manual_download',
                'download_url': file_url,
                'content_type': response.headers.get('content-type'),
                'size_bytes': save_result.get('size_bytes'),
                'sha256_hash': save_result.get('sha256_hash'),
                'http_status_code': 200
            })
            
            return jsonify({
                "status": "ok",
                "saved_path": save_result.get('saved_path'),
                "filename": save_result.get('saved_name'),
                "parse_result": save_result.get('parse_result')
            }), 201
        else:
            return jsonify({"error": save_result.get('error', 'Failed to save')}), 400
    
    except Exception as e:
        app.logger.error(f"Download error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/files", methods=["GET"])
def api_list_files():
    """Список всех скачанных файлов"""
    source_entity_type = request.args.get("source_entity_type")
    source_endpoint = request.args.get("source_endpoint")
    limit = request.args.get("limit", 100, type=int)
    
    files = get_downloaded_files(source_endpoint=source_endpoint, source_entity_type=source_entity_type, limit=limit)
    
    return jsonify({
        "status": "ok",
        "count": len(files),
        "files": files
    })


@app.route("/api/files/<int:file_id>", methods=["GET"])
def api_file_info(file_id):
    """Информация о конкретном файле"""
    from db_file_downloads import get_downloaded_files
    files = get_downloaded_files(limit=100)  # TODO: improve to get by ID
    
    file_data = next((f for f in files if f.get('id') == file_id), None)
    if not file_data:
        return jsonify({"error": "File not found"}), 404
    
    return jsonify({
        "status": "ok",
        **file_data
    })


@app.route("/api/files/<int:file_id>/download", methods=["GET"])
def api_download_file_by_id(file_id):
    """Скачать загруженный файл"""
    from db_file_downloads import get_downloaded_files
    files = get_downloaded_files(limit=100)
    
    file_data = next((f for f in files if f.get('id') == file_id), None)
    if not file_data or not file_data.get('saved_path'):
        return jsonify({"error": "File not found"}), 404
    
    try:
        file_path = file_data.get('saved_path')
        if os.path.exists(file_path):
            return send_file(
                file_path,
                as_attachment=True,
                download_name=file_data.get('saved_name')
            )
        else:
            return jsonify({"error": "File not found on disk"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/files/<int:file_id>/data", methods=["GET"])
def api_file_parsed_data(file_id):
    """Просмотр парсенных данных из файла"""
    from db_file_downloads import get_downloaded_files
    files = get_downloaded_files(limit=100)
    
    file_data = next((f for f in files if f.get('id') == file_id), None)
    if not file_data:
        return jsonify({"error": "File not found"}), 404
    
    parsed_metadata = {}
    if file_data.get('parsed_metadata'):
        try:
            parsed_metadata = json.loads(file_data['parsed_metadata']) if isinstance(file_data['parsed_metadata'], str) else file_data['parsed_metadata']
        except:
            pass
    
    return jsonify({
        "status": "ok",
        "file_id": file_id,
        "saved_name": file_data.get('saved_name'),
        "parse_status": file_data.get('parse_status'),
        "parsed_metadata": parsed_metadata
    })


@app.route("/api/files/stats", methods=["GET"])
def api_files_stats():
    """Статистика по скачанным файлам"""
    stats = get_file_stats()
    
    return jsonify({
        "status": "ok",
        "stats": stats
    })


@app.route("/api/discovery/endpoints", methods=["GET"])
def api_discovery_endpoints():
    """Список endpoints для поиска файлов"""
    endpoints = get_discover_endpoints()
    
    return jsonify({
        "status": "ok",
        "endpoints_count": len(endpoints),
        "endpoints": endpoints
    })


# ==================== EXPORT/BACKUP ENDPOINTS ====================

@app.route("/api/export/products", methods=["GET"])
def api_export_products():
    """Экспортировать товары в JSON"""
    stats = get_stats()
    
    return jsonify({
        "status": "ok",
        "export_time": datetime.now().isoformat(),
        "stats": stats,
        "message": "Use /all page for full product list"
    })


@app.errorhandler(Exception)
def handle_error(error):
    app.logger.error(f"Error: {error}")
    return render_template("error.html", error=str(error)), 500


if __name__ == "__main__":
    # Запускаем демон кэширования
    start_cache_daemon()
    
    # Запускаем Flask в режиме разработки с автообновлением шаблонов и статики
    app.run(host="0.0.0.0", port=5000, debug=True, threaded=True)

