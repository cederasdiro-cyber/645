"""
File parsing module for Excel, PDF, CSV, and text documents
"""

import io
import csv
import json
import hashlib
from datetime import datetime

try:
    import pandas as pd
except ImportError:
    pd = None

try:
    from openpyxl import load_workbook
except ImportError:
    load_workbook = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from docx import Document
except ImportError:
    Document = None


def get_file_hash(content):
    """Вычисляет хеш файла"""
    if isinstance(content, str):
        content = content.encode('utf-8')
    return hashlib.md5(content).hexdigest()


def parse_excel(file_content, filename):
    """Парсит Excel файл"""
    try:
        file_obj = io.BytesIO(file_content)
        
        if pd:
            # Используем pandas если доступна
            excel_file = pd.ExcelFile(file_obj)
            sheets = {}
            
            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(file_obj, sheet_name=sheet_name)
                sheets[sheet_name] = df.to_dict('records')
            
            return {
                'format': 'excel',
                'sheets': sheets,
                'sheet_names': list(sheets.keys()),
                'total_rows': sum(len(data) for data in sheets.values())
            }
        elif load_workbook:
            # Fallback на openpyxl
            wb = load_workbook(file_obj)
            sheets = {}
            
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                data = []
                headers = []
                
                for idx, row in enumerate(ws.iter_rows(values_only=True)):
                    if idx == 0:
                        headers = [str(h) if h else f"col_{i}" for i, h in enumerate(row)]
                    else:
                        row_dict = {headers[i]: cell for i, cell in enumerate(row)}
                        data.append(row_dict)
                
                sheets[sheet_name] = data
            
            return {
                'format': 'excel',
                'sheets': sheets,
                'sheet_names': list(sheets.keys()),
                'total_rows': sum(len(data) for data in sheets.values())
            }
        else:
            return {'error': 'Excel parsing not available (install openpyxl or pandas)'}
    
    except Exception as e:
        return {'error': f'Failed to parse Excel: {str(e)}'}


def parse_csv(file_content, filename):
    """Парсит CSV файл"""
    try:
        if isinstance(file_content, bytes):
            file_content = file_content.decode('utf-8', errors='ignore')
        
        file_obj = io.StringIO(file_content)
        reader = csv.DictReader(file_obj)
        rows = list(reader)
        
        return {
            'format': 'csv',
            'data': rows,
            'total_rows': len(rows),
            'columns': list(rows[0].keys()) if rows else []
        }
    
    except Exception as e:
        return {'error': f'Failed to parse CSV: {str(e)}'}


def parse_pdf(file_content, filename):
    """Парсит PDF файл"""
    try:
        if not PdfReader:
            return {'error': 'PDF parsing not available (install pypdf)'}
        
        file_obj = io.BytesIO(file_content)
        pdf = PdfReader(file_obj)
        
        pages = []
        for page_num, page in enumerate(pdf.pages):
            text = page.extract_text()
            pages.append({
                'page': page_num + 1,
                'text': text,
                'lines': text.split('\n') if text else []
            })
        
        return {
            'format': 'pdf',
            'pages': pages,
            'total_pages': len(pages),
            'total_text': ''.join(p['text'] for p in pages)
        }
    
    except Exception as e:
        return {'error': f'Failed to parse PDF: {str(e)}'}


def parse_docx(file_content, filename):
    """Парсит Word документ"""
    try:
        if not Document:
            return {'error': 'DOCX parsing not available (install python-docx)'}
        
        file_obj = io.BytesIO(file_content)
        doc = Document(file_obj)
        
        content = {
            'paragraphs': [],
            'tables': [],
            'total_paragraphs': len(doc.paragraphs),
            'total_tables': len(doc.tables)
        }
        
        # Парсим параграфы
        for para in doc.paragraphs:
            if para.text.strip():
                content['paragraphs'].append(para.text)
        
        # Парсим таблицы
        for table_idx, table in enumerate(doc.tables):
            table_data = []
            for row in table.rows:
                row_data = [cell.text for cell in row.cells]
                table_data.append(row_data)
            content['tables'].append({
                'table_num': table_idx + 1,
                'data': table_data
            })
        
        return {
            'format': 'docx',
            **content
        }
    
    except Exception as e:
        return {'error': f'Failed to parse DOCX: {str(e)}'}


def parse_text(file_content, filename):
    """Парсит текстовый файл"""
    try:
        if isinstance(file_content, bytes):
            text = file_content.decode('utf-8', errors='ignore')
        else:
            text = file_content
        
        lines = text.split('\n')
        
        return {
            'format': 'text',
            'text': text,
            'lines': lines,
            'total_lines': len(lines),
            'total_chars': len(text)
        }
    
    except Exception as e:
        return {'error': f'Failed to parse text: {str(e)}'}


def parse_json(file_content, filename):
    """Парсит JSON файл"""
    try:
        if isinstance(file_content, bytes):
            text = file_content.decode('utf-8')
        else:
            text = file_content
        
        data = json.loads(text)
        
        # Если это список, берём первые 100 элементов
        if isinstance(data, list):
            return {
                'format': 'json',
                'data': data[:100],
                'total_items': len(data),
                'is_list': True
            }
        else:
            return {
                'format': 'json',
                'data': data,
                'is_list': False
            }
    
    except Exception as e:
        return {'error': f'Failed to parse JSON: {str(e)}'}


def detect_file_type(filename):
    """Определяет тип файла по расширению"""
    filename_lower = filename.lower()
    
    if filename_lower.endswith(('.xlsx', '.xls')):
        return 'excel'
    elif filename_lower.endswith('.csv'):
        return 'csv'
    elif filename_lower.endswith('.pdf'):
        return 'pdf'
    elif filename_lower.endswith('.docx'):
        return 'docx'
    elif filename_lower.endswith('.txt'):
        return 'text'
    elif filename_lower.endswith('.json'):
        return 'json'
    else:
        return 'unknown'


def parse_file(file_content, filename):
    """Парсит файл в зависимости от его типа"""
    file_type = detect_file_type(filename)
    
    if file_type == 'excel':
        return parse_excel(file_content, filename)
    elif file_type == 'csv':
        return parse_csv(file_content, filename)
    elif file_type == 'pdf':
        return parse_pdf(file_content, filename)
    elif file_type == 'docx':
        return parse_docx(file_content, filename)
    elif file_type == 'json':
        return parse_json(file_content, filename)
    elif file_type == 'text':
        return parse_text(file_content, filename)
    else:
        return {
            'format': 'unknown',
            'error': f'Unsupported file type: {file_type}'
        }


def extract_purchase_data(parsed_data):
    """Извлекает данные о закупках из распарсенного файла"""
    purchases = []
    
    if parsed_data.get('format') == 'excel':
        # Ищем таблицу с закупками
        for sheet_name, rows in parsed_data.get('sheets', {}).items():
            if 'закупк' in sheet_name.lower() or 'purchas' in sheet_name.lower():
                for row in rows:
                    purchase = {
                        'purchase_number': row.get('номер') or row.get('number') or row.get('Номер'),
                        'description': row.get('описание') or row.get('description') or row.get('Описание'),
                        'amount': row.get('сумма') or row.get('amount') or row.get('Сумма'),
                        'status': row.get('статус') or row.get('status') or 'active',
                        'company_name': row.get('компания') or row.get('company') or row.get('Компания'),
                        'start_date': row.get('дата_начала') or row.get('start_date'),
                        'end_date': row.get('дата_конца') or row.get('end_date'),
                    }
                    if purchase['purchase_number']:
                        purchases.append(purchase)
    
    elif parsed_data.get('format') == 'csv':
        for row in parsed_data.get('data', []):
            purchase = {
                'purchase_number': row.get('номер') or row.get('number') or row.get('Номер'),
                'description': row.get('описание') or row.get('description') or row.get('Описание'),
                'amount': row.get('сумма') or row.get('amount') or row.get('Сумма'),
                'status': row.get('статус') or row.get('status') or 'active',
                'company_name': row.get('компания') or row.get('company') or row.get('Компания'),
            }
            if purchase['purchase_number']:
                purchases.append(purchase)
    
    return purchases


def extract_seller_data(parsed_data):
    """Извлекает данные о продавцах из распарсенного файла"""
    sellers = []
    
    if parsed_data.get('format') == 'excel':
        for sheet_name, rows in parsed_data.get('sheets', {}).items():
            if 'продавец' in sheet_name.lower() or 'seller' in sheet_name.lower() or 'поставщик' in sheet_name.lower():
                for row in rows:
                    seller = {
                        'seller_name': row.get('название') or row.get('name') or row.get('Название'),
                        'seller_bin': row.get('бин') or row.get('bin') or row.get('БИН'),
                        'address': row.get('адрес') or row.get('address') or row.get('Адрес'),
                        'contact_phone': row.get('телефон') or row.get('phone') or row.get('Телефон'),
                        'contact_email': row.get('почта') or row.get('email') or row.get('Email'),
                        'products': row.get('товары') or row.get('products') or row.get('Товары'),
                    }
                    if seller['seller_name']:
                        sellers.append(seller)
    
    elif parsed_data.get('format') == 'csv':
        for row in parsed_data.get('data', []):
            seller = {
                'seller_name': row.get('название') or row.get('name') or row.get('Название'),
                'seller_bin': row.get('бин') or row.get('bin') or row.get('БИН'),
                'address': row.get('адрес') or row.get('address') or row.get('Адрес'),
                'contact_phone': row.get('телефон') or row.get('phone') or row.get('Телефон'),
                'contact_email': row.get('почта') or row.get('email') or row.get('Email'),
            }
            if seller['seller_name']:
                sellers.append(seller)
    
    return sellers


def extract_user_data(parsed_data):
    """Извлекает данные о пользователях из распарсенного файла"""
    users = []
    
    if parsed_data.get('format') == 'excel':
        for sheet_name, rows in parsed_data.get('sheets', {}).items():
            if 'пользователь' in sheet_name.lower() or 'user' in sheet_name.lower():
                for row in rows:
                    user = {
                        'username': row.get('пользователь') or row.get('username') or row.get('Пользователь'),
                        'email': row.get('почта') or row.get('email') or row.get('Email'),
                        'phone': row.get('телефон') or row.get('phone') or row.get('Телефон'),
                        'company_name': row.get('компания') or row.get('company') or row.get('Компания'),
                        'role': row.get('роль') or row.get('role') or row.get('Роль'),
                        'status': row.get('статус') or row.get('status') or 'active',
                    }
                    if user['username']:
                        users.append(user)
    
    elif parsed_data.get('format') == 'csv':
        for row in parsed_data.get('data', []):
            user = {
                'username': row.get('пользователь') or row.get('username') or row.get('Пользователь'),
                'email': row.get('почта') or row.get('email') or row.get('Email'),
                'phone': row.get('телефон') or row.get('phone') or row.get('Телефон'),
                'company_name': row.get('компания') or row.get('company') or row.get('Компания'),
                'role': row.get('роль') or row.get('role') or row.get('Роль'),
                'status': row.get('статус') or row.get('status') or 'active',
            }
            if user['username']:
                users.append(user)
    
    return users
