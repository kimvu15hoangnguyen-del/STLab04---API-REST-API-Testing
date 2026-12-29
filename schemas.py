"""JSON Schema của EduCanteen API."""
CATEGORIES = ["RICE", "NOODLE", "DRINK", "SNACK"]

DISH = {
    "type": "object",
    "required": ["id", "name", "category", "price", "stock", "available"],
    "additionalProperties": False,
    "properties": {
        "id": {"type": "integer", "minimum": 1},
        "name": {"type": "string", "minLength": 2, "maxLength": 60},
        "category": {"enum": CATEGORIES},
        "price": {"type": "integer", "minimum": 1000, "maximum": 200000, "multipleOf": 1000},
        "stock": {"type": "integer", "minimum": 0},
        "available": {"type": "boolean"},
    },
}

DISH_PAGE = {
    "type": "object",
    "required": ["items", "page", "limit", "total", "total_pages"],
    "properties": {
        "items": {"type": "array", "items": DISH, "maxItems": 20},
        "page": {"type": "integer", "minimum": 1},
        "limit": {"type": "integer", "minimum": 1, "maximum": 20},
        "total": {"type": "integer", "minimum": 0},
        "total_pages": {"type": "integer", "minimum": 0},
    },
}

LOGIN = {
    "type": "object",
    "required": ["access_token", "token_type", "role"],
    "properties": {
        "access_token": {"type": "string", "minLength": 16},
        "token_type": {"const": "bearer"},
        "role": {"enum": ["STAFF", "STUDENT"]},
    },
}

ORDER = {
    "type": "object",
    "required": ["id", "student_id", "status", "items", "total", "created_at"],
    "properties": {
        "id": {"type": "integer", "minimum": 1},
        "student_id": {"type": "integer"},
        "status": {"enum": ["PENDING", "PREPARING", "DONE", "CANCELLED"]},
        "items": {"type": "array", "minItems": 1, "maxItems": 5, "items": {
            "type": "object",
            "required": ["dish_id", "quantity", "unit_price", "line_total"],
            "properties": {
                "dish_id": {"type": "integer"},
                "quantity": {"type": "integer", "minimum": 1, "maximum": 10},
                "unit_price": {"type": "integer"},
                "line_total": {"type": "integer"},
            },
        }},
        "total": {"type": "integer", "minimum": 0},
        "created_at": {"type": "string"},
    },
}

ERROR = {
    "type": "object",
    "required": ["error"],
    "properties": {"error": {
        "type": "object",
        "required": ["code", "message"],
        "properties": {"code": {"type": "string"}, "message": {"type": "string"}},
    }},
}
