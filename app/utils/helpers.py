from datetime import datetime, date
from typing import Dict, Any


def format_date(dt: datetime) -> str:
    """Format datetime to string"""
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def format_date_only(d: date) -> str:
    """Format date to string"""
    return d.strftime("%Y-%m-%d")


def paginate_results(skip: int, limit: int, total: int) -> Dict[str, Any]:
    """Generate pagination metadata"""
    total_pages = (total + limit - 1) // limit
    current_page = (skip // limit) + 1
    
    return {
        "total": total,
        "page": current_page,
        "per_page": limit,
        "total_pages": total_pages,
        "has_next": current_page < total_pages,
        "has_prev": current_page > 1
    }


def sanitize_query(query: str) -> str:
    """Sanitize search query"""
    # Remove special regex characters
    special_chars = ['$', '^', '*', '+', '?', '.', '[', ']', '{', '}', '(', ')', '|', '\\']
    for char in special_chars:
        query = query.replace(char, f'\\{char}')
    return query.strip()
