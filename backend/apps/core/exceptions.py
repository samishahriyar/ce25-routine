from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


class ConflictError(APIException):
    """HTTP 409 optimistic locking / version conflict exception."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "This record was updated by someone else. Reload the latest values and try again."
    default_code = "version_conflict"

    def __init__(self, detail=None, current=None, code=None):
        self.current = current
        super().__init__(detail=detail or self.default_detail, code=code or self.default_code)


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    code = getattr(exc, "default_code", "error")
    if isinstance(exc, ConflictError):
        payload = {
            "detail": str(exc.detail),
            "code": "version_conflict",
        }
        if exc.current is not None:
            payload["current"] = exc.current
        response.data = payload
        return response

    if isinstance(data, dict):
        if "detail" in data and len(data) == 1:
            detail = data["detail"]
            detail_code = getattr(detail, "code", code)
            response.data = {
                "detail": str(detail),
                "code": str(detail_code),
            }
        else:
            detail_msg = data.get("detail")
            if not detail_msg:
                # Flatten first readable field error for banners/toasts
                first_key, first_val = next(iter(data.items()), ("error", "Request failed."))
                if isinstance(first_val, (list, tuple)) and first_val:
                    detail_msg = f"{first_key}: {first_val[0]}"
                else:
                    detail_msg = f"{first_key}: {first_val}"
            response.data = {
                "detail": str(detail_msg),
                "code": str(code),
                "errors": data,
            }
    elif isinstance(data, list):
        response.data = {
            "detail": str(data[0]) if data else "Request failed.",
            "code": str(code),
            "errors": data,
        }
    return response
