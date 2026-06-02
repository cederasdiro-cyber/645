"""
Module for discovering and extracting file candidates from API responses
Searches recursively for file references in JSON data
"""

import re
from urllib.parse import urljoin, urlparse


# Ключевые слова, по которым ищем файлы
FILE_KEY_PATTERNS = [
    'file', 'files', 'document', 'documents', 'attachment', 'attachments',
    'upload', 'uploads', 'download', 'downloadUrl', 'url', 'href', 'link', 'path',
    'fileId', 'documentId', 'attachmentId', 'name', 'fileName', 'originalName',
    'mimeType', 'extension', 'contentType', 'fileUrl', 'docUrl', 'docLink',
    'resource', 'resources', 'asset', 'assets', 'media', 'archive',
    'pdf', 'excel', 'word', 'image', 'certificate', 'application',
]

# Расширения файлов, которые нас интересуют
INTERESTING_EXTENSIONS = {
    'pdf', 'xls', 'xlsx', 'doc', 'docx', 'zip', 'rar', '7z',
    'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff',
    'txt', 'csv', 'xml', 'json',
    'ppt', 'pptx', 'odt', 'ods', 'pem', 'cer', 'crt'
}

# Типы контента для файлов
FILE_MIME_TYPES = {
    'application/pdf': 'pdf',
    'application/vnd.ms-excel': 'xls',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx',
    'application/msword': 'doc',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
    'application/zip': 'zip',
    'application/x-rar-compressed': 'rar',
    'application/x-7z-compressed': '7z',
    'image/jpeg': 'jpg',
    'image/png': 'png',
    'image/gif': 'gif',
    'text/plain': 'txt',
    'text/csv': 'csv',
    'application/xml': 'xml',
    'application/json': 'json',
}


def is_url_like(value):
    """Проверяет, похоже ли значение на URL"""
    if not isinstance(value, str):
        return False
    
    value = value.strip()
    
    # Абсолютный URL
    if value.startswith(('http://', 'https://', 'ftp://')):
        return True
    
    # Относительный путь к файлу
    if value.startswith(('/api/', '/awp-api/', '/files/', '/download/', '/documents/')):
        return True
    
    # Похоже на путь
    if '/' in value and ('.' in value or 'download' in value.lower()):
        return True
    
    return False


def extract_extension_from_path(path):
    """Извлекает расширение из пути"""
    if not isinstance(path, str):
        return None
    
    match = re.search(r'\.([a-zA-Z0-9]+)(?:\?|$)', path)
    if match:
        return match.group(1).lower()
    
    return None


def is_interesting_file(filename, mime_type=None):
    """Проверяет, интересует ли нас этот файл"""
    if not filename and not mime_type:
        return False
    
    if filename:
        ext = extract_extension_from_path(filename)
        if ext in INTERESTING_EXTENSIONS:
            return True
    
    if mime_type:
        # Проверяем, начинается ли mime type с известных типов
        for known_mime in FILE_MIME_TYPES.keys():
            if mime_type.startswith(known_mime.split('/')[0]):
                return True
        
        # Любой тип с application или image
        if mime_type.startswith(('application/', 'image/')):
            return True
    
    return False


def normalize_file_candidate(candidate, source_context):
    """Нормализует кандидата файла в единый формат"""
    if isinstance(candidate, dict):
        return {
            'name': candidate.get('fileName') or candidate.get('name') or candidate.get('originalName'),
            'url': candidate.get('url') or candidate.get('downloadUrl') or candidate.get('fileUrl'),
            'size': candidate.get('size') or candidate.get('fileSize'),
            'mime_type': candidate.get('mimeType') or candidate.get('contentType'),
            'id': candidate.get('id') or candidate.get('fileId') or candidate.get('documentId'),
            'raw': candidate,
            'source_context': source_context
        }
    elif isinstance(candidate, str):
        # Строка, которая похожа на URL
        return {
            'name': extract_filename_from_url(candidate),
            'url': candidate,
            'raw': candidate,
            'source_context': source_context
        }
    
    return None


def extract_filename_from_url(url):
    """Извлекает имя файла из URL"""
    if not url:
        return None
    
    # Убираем query string
    clean_url = url.split('?')[0]
    
    # Берём последнюю часть пути
    parts = clean_url.split('/')
    filename = parts[-1] if parts else None
    
    # Если это выглядит как ID, а не имя файла, вернём None
    if filename and (filename.isdigit() or len(filename) < 3):
        return None
    
    return filename if filename else None


def find_file_candidates_recursive(data, source_context=None, max_depth=10, current_depth=0):
    """
    Рекурсивно ищет кандидатов файлов в JSON структуре
    """
    if current_depth > max_depth:
        return []
    
    candidates = []
    
    if isinstance(data, dict):
        for key, value in data.items():
            key_lower = key.lower()
            
            # Проверяем ключи, указывающие на файлы
            if any(pattern in key_lower for pattern in FILE_KEY_PATTERNS):
                # Значение это список файлов
                if isinstance(value, list):
                    for item in value:
                        if isinstance(item, (dict, str)):
                            candidate = normalize_file_candidate(item, {
                                'found_in': key,
                                'source_context': source_context
                            })
                            if candidate and (candidate.get('url') or candidate.get('name')):
                                candidates.append(candidate)
                
                # Значение это один файл
                elif isinstance(value, (dict, str)):
                    candidate = normalize_file_candidate(value, {
                        'found_in': key,
                        'source_context': source_context
                    })
                    if candidate and (candidate.get('url') or candidate.get('name')):
                        candidates.append(candidate)
            
            # Проверяем URL-подобные значения
            elif key_lower in ('url', 'href', 'link', 'path', 'download_url', 'file_url'):
                if is_url_like(value):
                    ext = extract_extension_from_path(value)
                    if ext and ext in INTERESTING_EXTENSIONS:
                        ctx = source_context or {}
                        candidates.append({
                            'name': extract_filename_from_url(value),
                            'url': value,
                            'raw': value,
                            'source_context': {**ctx, 'found_in': key}
                        })
            
            # Рекурсивный поиск в значениях
            if isinstance(value, (dict, list)):
                candidates.extend(find_file_candidates_recursive(
                    value, source_context, max_depth, current_depth + 1
                ))
    
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, (dict, list)):
                candidates.extend(find_file_candidates_recursive(
                    item, source_context, max_depth, current_depth + 1
                ))
    
    return candidates


def build_download_urls(candidate, base_url="https://e-ondiris.gov.kz"):
    """
    Формирует список возможных URL-ов для скачивания файла
    """
    urls = []
    
    # Если уже есть URL
    if candidate.get('url'):
        url = candidate['url'].strip()
        
        if url.startswith(('http://', 'https://')):
            urls.append(url)
        elif url.startswith('/'):
            urls.append(urljoin(base_url, url))
        else:
            # Может быть относительный путь
            urls.append(urljoin(base_url, url))
    
    # Если есть ID файла, пытаемся сформировать URL-ы
    if candidate.get('id'):
        file_id = candidate['id']
        
        # Возможные download endpoints
        download_endpoints = [
            f"/awp-api/document/{file_id}",
            f"/awp-api/file/{file_id}",
            f"/awp-api/attachment/{file_id}",
            f"/api/files/{file_id}",
            f"/api/documents/{file_id}",
            f"/files/download/{file_id}",
            f"/download/{file_id}",
        ]
        
        for endpoint in download_endpoints:
            urls.append(urljoin(base_url, endpoint))
    
    # Если есть только имя файла, пытаемся поискать его
    if candidate.get('name') and len(urls) == 0:
        # Попробуем несколько путей
        filename = candidate['name']
        paths = [
            f"/files/{filename}",
            f"/downloads/{filename}",
            f"/attachments/{filename}",
            f"/documents/{filename}",
        ]
        
        for path in paths:
            urls.append(urljoin(base_url, path))
    
    return urls


def get_discover_endpoints():
    """Возвращает список endpoints-ов для discovery"""
    base = "https://e-ondiris.gov.kz/awp-api"
    
    return [
        # Основные endpoints, которые мы уже используем
        ("registry-front", f"{base}/registry-front"),
        ("ktp-registry-manufacturers", f"{base}/ktp-registry-manufacturers"),
        
        # Документы и файлы
        ("documents", f"{base}/documents"),
        ("files", f"{base}/files"),
        ("attachments", f"{base}/attachments"),
        
        # Закупки
        ("purchases", f"{base}/purchases"),
        ("procurement", f"{base}/procurement"),
        ("tenders", f"{base}/tenders"),
        
        # Заявки и заявители
        ("applications", f"{base}/applications"),
        ("applicants", f"{base}/applicants"),
        
        # История
        ("history", f"{base}/history"),
        ("audit-log", f"{base}/audit-log"),
        
        # Производители и продавцы
        ("manufacturers", f"{base}/manufacturers"),
        ("sellers", f"{base}/sellers"),
        ("suppliers", f"{base}/suppliers"),
        
        # Товары и каталог
        ("catalog", f"{base}/catalog"),
        ("products", f"{base}/products"),
        ("items", f"{base}/items"),
        
        # Сертификаты
        ("certificates", f"{base}/certificates"),
        ("certificates-upload", f"{base}/certificates-upload"),
        
        # Пользователи
        ("users", f"{base}/users"),
        ("user-documents", f"{base}/user-documents"),
        
        # Технические документы
        ("specifications", f"{base}/specifications"),
        ("technical-docs", f"{base}/technical-docs"),
        
        # Коммерческие предложения
        ("offers", f"{base}/offers"),
        ("commercial-proposals", f"{base}/commercial-proposals"),
    ]
