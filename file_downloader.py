"""
Module for downloading, saving and parsing files from e-Ondiris
"""

import os
import hashlib
import mimetypes
from pathlib import Path
from urllib.parse import urlparse
import re
import logging

try:
    from pypdf import PdfReader
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

try:
    from docx import Document as DocxDocument
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

logger = logging.getLogger(__name__)

# Базовая папка для скачанных файлов
DOWNLOADS_BASE = "downloaded_files"

# Структура папок по типам
FOLDER_STRUCTURE = {
    'registry-front': 'registry-front',
    'manufacturers': 'manufacturers',
    'purchases': 'purchases',
    'sellers': 'sellers',
    'users': 'users',
    'products': 'products',
    'documents': 'documents',
    'certificates': 'certificates',
    'unknown': 'unknown'
}


def sanitize_filename(filename):
    """Делает имя файла безопасным для всех ОС"""
    if not filename:
        return "file"
    
    # Убираем запрещённые символы Windows
    invalid_chars = r'[<>:"/\\|?*]'
    filename = re.sub(invalid_chars, '_', filename)
    
    # Убираем начальные/конечные пробелы и точки
    filename = filename.strip('. ')
    
    # Ограничиваем длину
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:255-len(ext)] + ext
    
    return filename or "file"


def get_file_extension(content_type):
    """Определяет расширение по Content-Type"""
    if not content_type:
        return None
    
    # Убираем параметры
    content_type = content_type.split(';')[0].strip()
    
    ext_map = {
        'application/pdf': '.pdf',
        'application/vnd.ms-excel': '.xls',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': '.xlsx',
        'application/msword': '.doc',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
        'application/zip': '.zip',
        'image/jpeg': '.jpg',
        'image/png': '.png',
        'text/plain': '.txt',
        'text/csv': '.csv',
        'application/xml': '.xml',
        'application/json': '.json',
    }
    
    return ext_map.get(content_type)


def compute_sha256(file_path):
    """Вычисляет SHA256 хеш файла"""
    sha256_hash = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def get_save_path(entity_type=None, filename=None):
    """Определяет путь сохранения файла"""
    # Определяем подпапку по типу entity
    subfolder = FOLDER_STRUCTURE.get(entity_type, FOLDER_STRUCTURE['unknown'])
    
    # Создаём полный путь
    full_path = os.path.join(DOWNLOADS_BASE, subfolder)
    os.makedirs(full_path, exist_ok=True)
    
    return full_path


def find_unique_filename(file_path):
    """Находит уникальное имя файла, если файл уже существует"""
    if not os.path.exists(file_path):
        return file_path
    
    # Разбиваем на части
    base_path, filename = os.path.split(file_path)
    name, ext = os.path.splitext(filename)
    
    # Добавляем счётчик
    counter = 1
    while True:
        new_name = f"{name}_{counter}{ext}"
        new_path = os.path.join(base_path, new_name)
        if not os.path.exists(new_path):
            return new_path
        counter += 1


def parse_pdf_file(file_path):
    """Парсит PDF файл"""
    if not HAS_PYPDF:
        return {'error': 'pypdf not installed'}
    
    try:
        with open(file_path, 'rb') as f:
            pdf = PdfReader(f)
            
            pages = []
            for page_num, page in enumerate(pdf.pages):
                try:
                    text = page.extract_text()
                    pages.append({
                        'page': page_num + 1,
                        'text': text[:1000] if text else ''  # Первые 1000 символов
                    })
                except Exception as e:
                    logger.warning(f"Failed to extract page {page_num}: {e}")
            
            return {
                'format': 'pdf',
                'page_count': len(pdf.pages),
                'pages_preview': pages[:5],  # Первые 5 страниц
                'extracted_text': ' '.join(p.get('text', '') for p in pages)[:5000]
            }
    except Exception as e:
        return {'error': str(e)}


def parse_excel_file(file_path):
    """Парсит Excel файл"""
    if not HAS_PANDAS:
        return {'error': 'pandas not installed'}
    
    try:
        excel_file = pd.ExcelFile(file_path)
        sheets = {}
        
        for sheet_name in excel_file.sheet_names[:5]:  # Первые 5 листов
            try:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
                sheets[sheet_name] = {
                    'rows': len(df),
                    'columns': list(df.columns),
                    'preview': df.head(3).to_dict('records')
                }
            except Exception as e:
                logger.warning(f"Failed to parse sheet {sheet_name}: {e}")
        
        return {
            'format': 'excel',
            'sheets': sheets,
            'total_sheets': len(excel_file.sheet_names)
        }
    except Exception as e:
        return {'error': str(e)}


def parse_docx_file(file_path):
    """Парсит Word документ"""
    if not HAS_DOCX:
        return {'error': 'python-docx not installed'}
    
    try:
        doc = DocxDocument(file_path)
        
        paragraphs = []
        for para in doc.paragraphs[:20]:  # Первые 20 параграфов
            if para.text.strip():
                paragraphs.append(para.text[:500])
        
        return {
            'format': 'docx',
            'paragraph_count': len(doc.paragraphs),
            'table_count': len(doc.tables),
            'paragraphs_preview': paragraphs,
            'extracted_text': '\n'.join(paragraphs)[:5000]
        }
    except Exception as e:
        return {'error': str(e)}


def parse_text_file(file_path):
    """Парсит текстовый файл"""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read(10000)  # Первые 10KB
            lines = content.split('\n')
            
            return {
                'format': 'text',
                'line_count': len(lines),
                'content_preview': '\n'.join(lines[:20]),
                'total_size': os.path.getsize(file_path)
            }
    except Exception as e:
        return {'error': str(e)}


def parse_file(file_path):
    """Парсит файл в зависимости от его типа"""
    if not os.path.exists(file_path):
        return {'error': 'File not found'}
    
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()
    
    if ext == '.pdf':
        return parse_pdf_file(file_path)
    elif ext in {'.xls', '.xlsx'}:
        return parse_excel_file(file_path)
    elif ext == '.docx':
        return parse_docx_file(file_path)
    elif ext in {'.txt', '.csv', '.xml', '.json'}:
        return parse_text_file(file_path)
    else:
        # Пытаемся как текстовый файл
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(5000)
                return {
                    'format': 'generic_text',
                    'content_preview': content
                }
        except Exception as e:
            return {'error': f'Cannot parse file: {e}'}


def save_file(content, filename, entity_type=None, original_url=None):
    """
    Сохраняет файл и возвращает информацию о сохранении
    
    Returns: {'saved_path': ..., 'saved_name': ..., 'sha256': ..., ...}
    """
    try:
        # Санитизируем имя
        safe_filename = sanitize_filename(filename) if filename else "downloaded_file"
        
        # Определяем путь сохранения
        save_dir = get_save_path(entity_type)
        
        # Если нет расширения, пытаемся определить по Content-Type
        if '.' not in safe_filename:
            # Пытаемся угадать расширение
            if entity_type:
                safe_filename += ".bin"  # По умолчанию binary
        
        # Полный путь
        full_path = os.path.join(save_dir, safe_filename)
        
        # Если файл уже существует, находим уникальное имя
        full_path = find_unique_filename(full_path)
        
        # Сохраняем файл
        with open(full_path, 'wb') as f:
            f.write(content if isinstance(content, bytes) else content.encode('utf-8'))
        
        # Вычисляем хеш
        sha256 = compute_sha256(full_path)
        
        # Определяем Content-Type
        mime_type, _ = mimetypes.guess_type(full_path)
        
        # Парсим файл (если возможно)
        parse_result = parse_file(full_path)
        
        return {
            'saved': True,
            'saved_path': full_path,
            'saved_name': os.path.basename(full_path),
            'size_bytes': os.path.getsize(full_path),
            'sha256_hash': sha256,
            'content_type': mime_type,
            'parse_result': parse_result
        }
    
    except Exception as e:
        logger.error(f"Failed to save file: {e}")
        return {
            'saved': False,
            'error': str(e)
        }
