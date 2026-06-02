"""
Database module for storing and parsing downloaded files
Handles Excel, PDF, CSV, and text documents
"""

import sqlite3
import json
import os
from datetime import datetime
from threading import Lock

DB_FILE = "products.db"
db_lock = Lock()


def init_files_tables():
    """Создаёт таблицы для хранения файлов и их содержимого"""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # Таблица для загруженных файлов
    c.execute("""
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            file_type TEXT,
            file_url TEXT,
            company_name TEXT,
            file_size INTEGER,
            content BLOB,
            parsed_data TEXT,
            file_hash TEXT,
            downloaded_at TIMESTAMP,
            parsed_at TIMESTAMP,
            status TEXT DEFAULT 'pending',
            error_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(file_hash)
        )
    """)
    
    # Таблица для данных из файлов (структурированные данные)
    c.execute("""
        CREATE TABLE IF NOT EXISTS file_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            row_num INTEGER,
            column_name TEXT,
            value TEXT,
            data_type TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(file_id) REFERENCES files(id)
        )
    """)
    
    # Таблица для закупок (если парсим файлы закупок)
    c.execute("""
        CREATE TABLE IF NOT EXISTS purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            purchase_number TEXT,
            company_name TEXT,
            description TEXT,
            amount REAL,
            currency TEXT,
            start_date TIMESTAMP,
            end_date TIMESTAMP,
            status TEXT,
            raw_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(file_id) REFERENCES files(id)
        )
    """)
    
    # Таблица для продавцов/поставщиков
    c.execute("""
        CREATE TABLE IF NOT EXISTS sellers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            seller_name TEXT,
            seller_bin TEXT,
            address TEXT,
            contact_phone TEXT,
            contact_email TEXT,
            products TEXT,
            raw_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(file_id) REFERENCES files(id)
        )
    """)
    
    # Таблица для пользователей
    c.execute("""
        CREATE TABLE IF NOT EXISTS users_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            username TEXT,
            email TEXT,
            phone TEXT,
            company_name TEXT,
            role TEXT,
            status TEXT,
            raw_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(file_id) REFERENCES files(id)
        )
    """)
    
    # Индексы
    c.execute("CREATE INDEX IF NOT EXISTS idx_files_company ON files(company_name)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_files_type ON files(file_type)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_files_status ON files(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_file_data_file_id ON file_data(file_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_purchases_company ON purchases(company_name)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_sellers_name ON sellers(seller_name)")
    
    conn.commit()
    conn.close()


def add_file(filename, file_type, file_url, company_name, file_content, file_hash):
    """Добавляет файл в БД"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        try:
            c.execute("""
                INSERT INTO files 
                (filename, file_type, file_url, company_name, file_size, content, 
                 file_hash, downloaded_at, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                filename,
                file_type,
                file_url,
                company_name,
                len(file_content) if file_content else 0,
                file_content,
                file_hash,
                datetime.now().isoformat(),
                'downloaded'
            ))
            
            conn.commit()
            file_id = c.lastrowid
            conn.close()
            return file_id
        except sqlite3.IntegrityError:
            # Файл уже существует (по hash)
            conn.close()
            return None
        except Exception as e:
            conn.close()
            raise e


def update_file_parsing(file_id, parsed_data, status='parsed'):
    """Обновляет статус парсинга файла"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("""
            UPDATE files 
            SET parsed_data = ?, parsed_at = ?, status = ?
            WHERE id = ?
        """, (
            json.dumps(parsed_data) if parsed_data else None,
            datetime.now().isoformat(),
            status,
            file_id
        ))
        
        conn.commit()
        conn.close()


def set_file_error(file_id, error_message):
    """Устанавливает ошибку парсинга"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("""
            UPDATE files 
            SET status = 'error', error_message = ?
            WHERE id = ?
        """, (error_message, file_id))
        
        conn.commit()
        conn.close()


def add_file_data(file_id, data_rows):
    """Добавляет структурированные данные из файла"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        for row_num, row_data in enumerate(data_rows):
            for col_name, value in row_data.items():
                c.execute("""
                    INSERT INTO file_data 
                    (file_id, row_num, column_name, value, data_type)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    file_id,
                    row_num,
                    col_name,
                    str(value),
                    type(value).__name__
                ))
        
        conn.commit()
        conn.close()


def add_purchase(file_id, purchase_data):
    """Добавляет информацию о закупке"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("""
            INSERT INTO purchases 
            (file_id, purchase_number, company_name, description, amount, 
             currency, start_date, end_date, status, raw_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            file_id,
            purchase_data.get('purchase_number'),
            purchase_data.get('company_name'),
            purchase_data.get('description'),
            purchase_data.get('amount'),
            purchase_data.get('currency', 'KZT'),
            purchase_data.get('start_date'),
            purchase_data.get('end_date'),
            purchase_data.get('status', 'active'),
            json.dumps(purchase_data)
        ))
        
        conn.commit()
        conn.close()


def add_seller(file_id, seller_data):
    """Добавляет информацию о продавце/поставщике"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("""
            INSERT INTO sellers 
            (file_id, seller_name, seller_bin, address, contact_phone, 
             contact_email, products, raw_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            file_id,
            seller_data.get('seller_name'),
            seller_data.get('seller_bin'),
            seller_data.get('address'),
            seller_data.get('contact_phone'),
            seller_data.get('contact_email'),
            seller_data.get('products'),
            json.dumps(seller_data)
        ))
        
        conn.commit()
        conn.close()


def add_user(file_id, user_data):
    """Добавляет информацию о пользователе"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("""
            INSERT INTO users_data 
            (file_id, username, email, phone, company_name, role, status, raw_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            file_id,
            user_data.get('username'),
            user_data.get('email'),
            user_data.get('phone'),
            user_data.get('company_name'),
            user_data.get('role'),
            user_data.get('status', 'active'),
            json.dumps(user_data)
        ))
        
        conn.commit()
        conn.close()


def get_all_files(file_type=None, status=None, company_name=None, limit=100):
    """Получает все загруженные файлы с фильтрами"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        query = "SELECT id, filename, file_type, file_size, status, downloaded_at, company_name FROM files WHERE 1=1"
        params = []
        
        if file_type:
            query += " AND file_type = ?"
            params.append(file_type)
        
        if status:
            query += " AND status = ?"
            params.append(status)
        
        if company_name:
            query += " AND company_name = ?"
            params.append(company_name)
        
        query += " ORDER BY downloaded_at DESC LIMIT ?"
        params.append(limit)
        
        c.execute(query, params)
        files = []
        for row in c.fetchall():
            files.append({
                'id': row[0],
                'filename': row[1],
                'file_type': row[2],
                'file_size': row[3],
                'status': row[4],
                'downloaded_at': row[5],
                'company_name': row[6]
            })
        
        conn.close()
        return files


def get_file_content(file_id):
    """Получает содержимое файла"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("SELECT content, filename, file_type FROM files WHERE id = ?", (file_id,))
        row = c.fetchone()
        conn.close()
        
        if row:
            return {
                'content': row[0],
                'filename': row[1],
                'file_type': row[2]
            }
        return None


def get_purchases(company_name=None, limit=100):
    """Получает загруженные закупки"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        if company_name:
            c.execute("""
                SELECT id, purchase_number, company_name, description, amount, 
                       status, start_date FROM purchases 
                WHERE company_name = ? 
                ORDER BY start_date DESC LIMIT ?
            """, (company_name, limit))
        else:
            c.execute("""
                SELECT id, purchase_number, company_name, description, amount, 
                       status, start_date FROM purchases 
                ORDER BY start_date DESC LIMIT ?
            """, (limit,))
        
        purchases = []
        for row in c.fetchall():
            purchases.append({
                'id': row[0],
                'purchase_number': row[1],
                'company_name': row[2],
                'description': row[3],
                'amount': row[4],
                'status': row[5],
                'start_date': row[6]
            })
        
        conn.close()
        return purchases


def get_sellers(limit=100):
    """Получает загруженных продавцов"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute("""
            SELECT id, seller_name, seller_bin, address, contact_email, 
                   contact_phone FROM sellers 
            ORDER BY seller_name LIMIT ?
        """, (limit,))
        
        sellers = []
        for row in c.fetchall():
            sellers.append({
                'id': row[0],
                'seller_name': row[1],
                'seller_bin': row[2],
                'address': row[3],
                'contact_email': row[4],
                'contact_phone': row[5]
            })
        
        conn.close()
        return sellers


def get_users(company_name=None, limit=100):
    """Получает загруженных пользователей"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        if company_name:
            c.execute("""
                SELECT id, username, email, phone, company_name, role, status 
                FROM users_data 
                WHERE company_name = ? 
                ORDER BY username LIMIT ?
            """, (company_name, limit))
        else:
            c.execute("""
                SELECT id, username, email, phone, company_name, role, status 
                FROM users_data 
                ORDER BY username LIMIT ?
            """, (limit,))
        
        users = []
        for row in c.fetchall():
            users.append({
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'phone': row[3],
                'company_name': row[4],
                'role': row[5],
                'status': row[6]
            })
        
        conn.close()
        return users


def get_file_stats():
    """Статистика загруженных файлов"""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        # Всего файлов
        c.execute("SELECT COUNT(*) FROM files")
        total_files = c.fetchone()[0]
        
        # По типам
        c.execute("""
            SELECT file_type, COUNT(*) 
            FROM files 
            GROUP BY file_type
        """)
        by_type = {row[0]: row[1] for row in c.fetchall()}
        
        # Всего закупок
        c.execute("SELECT COUNT(*) FROM purchases")
        total_purchases = c.fetchone()[0]
        
        # Всего продавцов
        c.execute("SELECT COUNT(*) FROM sellers")
        total_sellers = c.fetchone()[0]
        
        # Всего пользователей
        c.execute("SELECT COUNT(*) FROM users_data")
        total_users = c.fetchone()[0]
        
        # Общий размер файлов
        c.execute("SELECT SUM(file_size) FROM files")
        total_size = c.fetchone()[0] or 0
        
        conn.close()
        
        return {
            'total_files': total_files,
            'files_by_type': by_type,
            'total_purchases': total_purchases,
            'total_sellers': total_sellers,
            'total_users': total_users,
            'total_size_mb': round(total_size / (1024*1024), 2)
        }
