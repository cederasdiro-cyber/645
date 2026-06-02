"""
Database module for tracking downloaded files and their metadata
"""

import sqlite3
import json
from datetime import datetime
from threading import Lock

DB_FILE = "products.db"
db_lock = Lock()


def init_file_downloads_tables():
    """Создаёт таблицы для отслеживания загруженных файлов"""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # Основная таблица файлов
    c.execute("""
        CREATE TABLE IF NOT EXISTS file_downloads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id TEXT,
            original_name TEXT,
            saved_name TEXT,
            saved_path TEXT,
            source_endpoint TEXT,
            source_entity_type TEXT,
            source_entity_id TEXT,
            source_product_name TEXT,
            source_company_name TEXT,
            download_url TEXT,
            content_type TEXT,
            size_bytes INTEGER,
            sha256_hash TEXT,
            downloaded_at TIMESTAMP,
            auth_used BOOLEAN DEFAULT 1,
            raw_file_object TEXT,
            parse_status TEXT,
            parse_error TEXT,
            extracted_text TEXT,
            parsed_metadata TEXT,
            download_error TEXT,
            http_status_code INTEGER,
            retry_count INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(sha256_hash)
        )
    """)
    
    # Таблица для найденных файловых кандидатов (ещё не скачанных)
    c.execute("""
        CREATE TABLE IF NOT EXISTS file_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_name TEXT,
            candidate_url TEXT,
            source_endpoint TEXT,
            source_entity_id TEXT,
            source_entity_type TEXT,
            raw_candidate_data TEXT,
            discovery_method TEXT,
            found_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            processed INTEGER DEFAULT 0,
            download_attempted INTEGER DEFAULT 0,
            download_status TEXT
        )
    """)
    
    # Таблица discovery - какие endpoints реально вернули файлы
    c.execute("""
        CREATE TABLE IF NOT EXISTS endpoint_discovery (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            endpoint_name TEXT,
            endpoint_url TEXT,
            has_files INTEGER DEFAULT 0,
            file_count INTEGER DEFAULT 0,
            last_check TIMESTAMP,
            http_status INTEGER,
            error_message TEXT,
            UNIQUE(endpoint_url)
        )
    """)
    
    # Индексы
    c.execute("CREATE INDEX IF NOT EXISTS idx_file_downloads_hash ON file_downloads(sha256_hash)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_file_downloads_entity ON file_downloads(source_entity_type, source_entity_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_file_downloads_endpoint ON file_downloads(source_endpoint)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_file_candidates_status ON file_candidates(download_status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_endpoint_discovery_url ON endpoint_discovery(endpoint_url)")
    
    conn.commit()
    conn.close()


def add_file_download(file_data):
    """Добавляет информацию о скачанном файле"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        try:
            c.execute("""
                INSERT INTO file_downloads (
                    file_id, original_name, saved_name, saved_path,
                    source_endpoint, source_entity_type, source_entity_id,
                    source_product_name, source_company_name, download_url,
                    content_type, size_bytes, sha256_hash, downloaded_at,
                    auth_used, raw_file_object, download_error, http_status_code
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                file_data.get('file_id'),
                file_data.get('original_name'),
                file_data.get('saved_name'),
                file_data.get('saved_path'),
                file_data.get('source_endpoint'),
                file_data.get('source_entity_type'),
                file_data.get('source_entity_id'),
                file_data.get('source_product_name'),
                file_data.get('source_company_name'),
                file_data.get('download_url'),
                file_data.get('content_type'),
                file_data.get('size_bytes'),
                file_data.get('sha256_hash'),
                datetime.now().isoformat(),
                file_data.get('auth_used', True),
                file_data.get('raw_file_object'),
                file_data.get('download_error'),
                file_data.get('http_status_code')
            ))
            conn.commit()
            file_id = c.lastrowid
            conn.close()
            return file_id
        except sqlite3.IntegrityError:
            conn.close()
            return None
        except Exception as e:
            conn.close()
            raise e


def add_file_candidate(candidate_data):
    """Добавляет кандидата для скачивания"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("""
            INSERT INTO file_candidates (
                candidate_name, candidate_url, source_endpoint,
                source_entity_id, source_entity_type, raw_candidate_data,
                discovery_method
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            candidate_data.get('name'),
            candidate_data.get('url'),
            candidate_data.get('source_endpoint'),
            candidate_data.get('source_entity_id'),
            candidate_data.get('source_entity_type'),
            json.dumps(candidate_data.get('raw_data', {})),
            candidate_data.get('discovery_method')
        ))
        
        conn.commit()
        file_id = c.lastrowid
        conn.close()
        return file_id


def update_file_parsing(file_id, parse_status, extracted_text=None, parsed_metadata=None, parse_error=None):
    """Обновляет информацию о парсинге файла"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("""
            UPDATE file_downloads
            SET parse_status = ?, extracted_text = ?, parsed_metadata = ?, parse_error = ?
            WHERE id = ?
        """, (
            parse_status,
            extracted_text,
            json.dumps(parsed_metadata) if parsed_metadata else None,
            parse_error,
            file_id
        ))
        
        conn.commit()
        conn.close()


def get_downloaded_files(limit=100, source_endpoint=None, source_entity_type=None):
    """Получает список скачанных файлов"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        query = "SELECT * FROM file_downloads WHERE 1=1"
        params = []
        
        if source_endpoint:
            query += " AND source_endpoint = ?"
            params.append(source_endpoint)
        
        if source_entity_type:
            query += " AND source_entity_type = ?"
            params.append(source_entity_type)
        
        query += " ORDER BY downloaded_at DESC LIMIT ?"
        params.append(limit)
        
        c.execute(query, params)
        files = [dict(row) for row in c.fetchall()]
        conn.close()
        return files


def get_file_candidates(processed=False, limit=100):
    """Получает кандидатов для скачивания"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        c.execute("""
            SELECT * FROM file_candidates
            WHERE processed = ? AND download_status IS NULL
            ORDER BY found_at DESC
            LIMIT ?
        """, (1 if processed else 0, limit))
        
        candidates = [dict(row) for row in c.fetchall()]
        conn.close()
        return candidates


def get_file_by_hash(sha256_hash):
    """Получает файл по хешу"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        c.execute("SELECT * FROM file_downloads WHERE sha256_hash = ?", (sha256_hash,))
        row = c.fetchone()
        conn.close()
        
        return dict(row) if row else None


def register_endpoint_discovery(endpoint_name, endpoint_url, has_files=False, file_count=0, http_status=None, error=None):
    """Регистрирует результат discovery endpoint-а"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        try:
            c.execute("""
                INSERT OR REPLACE INTO endpoint_discovery
                (endpoint_name, endpoint_url, has_files, file_count, last_check, http_status, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                endpoint_name,
                endpoint_url,
                has_files,
                file_count,
                datetime.now().isoformat(),
                http_status,
                error
            ))
            conn.commit()
        finally:
            conn.close()


def get_file_stats():
    """Получает статистику по файлам"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("SELECT COUNT(*) FROM file_downloads")
        total_files = c.fetchone()[0]
        
        c.execute("SELECT SUM(size_bytes) FROM file_downloads WHERE size_bytes IS NOT NULL")
        total_size = c.fetchone()[0] or 0
        
        c.execute("SELECT COUNT(*) FROM file_downloads WHERE parse_status = 'success'")
        parsed_files = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM file_downloads WHERE download_error IS NOT NULL")
        failed_files = c.fetchone()[0]
        
        c.execute("SELECT COUNT(DISTINCT source_endpoint) FROM file_downloads")
        unique_endpoints = c.fetchone()[0]
        
        c.execute("""
            SELECT source_entity_type, COUNT(*) as count
            FROM file_downloads
            GROUP BY source_entity_type
        """)
        by_type = {row[0]: row[1] for row in c.fetchall()}
        
        conn.close()
        
        return {
            'total_files': total_files,
            'total_size_mb': round(total_size / (1024*1024), 2),
            'parsed_files': parsed_files,
            'failed_files': failed_files,
            'unique_endpoints': unique_endpoints,
            'files_by_type': by_type
        }


def get_file_candidates(processed=False, limit=100):
    """Получает кандидатов файлов для скачивания"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        if processed:
            c.execute("""
                SELECT * FROM file_candidates
                WHERE processed = 1
                LIMIT ?
            """, (limit,))
        else:
            c.execute("""
                SELECT * FROM file_candidates
                WHERE processed = 0
                ORDER BY discovered_at DESC
                LIMIT ?
            """, (limit,))
        
        rows = c.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]


def mark_candidate_processed(candidate_id):
    """Отмечает кандидата как обработанного"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("""
            UPDATE file_candidates
            SET processed = 1, processed_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (candidate_id,))
        conn.commit()
        conn.close()

