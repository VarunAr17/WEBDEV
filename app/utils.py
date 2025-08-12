import math
from flask import request

def paginate_list(items, per_page=3, param_name="page"):
    try:
        page = int(request.args.get(param_name, 1))
        assert page > 0
    except (ValueError, AssertionError):
        page = 1

    total_items = len(items)
    total_pages = math.ceil(total_items / per_page)
    start = (page - 1) * per_page
    end = start + per_page
    return {
        "items": items[start:end],
        "total_items": total_items,
        "total_pages": total_pages,
        "current_page": page,
        "has_next": page < total_pages,
        "has_prev": page > 1,
        "param_name": param_name
    }
