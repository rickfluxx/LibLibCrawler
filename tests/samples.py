"""仅使用虚构作者和固定响应，不读取真实名单。"""

import json

from requests import Response

A, B = "a" * 32, "b" * 32


def response(data, status=200):
    result = Response()
    result.status_code = status
    result._content = json.dumps({"code": 0, "data": data}).encode()
    result._content_consumed = True
    return result


def author(uid):
    return response({"userDetail": {"uuid": uid, "nickname": uid[0]}})


def page(uid, number, size=10):
    total = {A: 21, B: 0}[uid]
    start = (number - 1) * size
    items = [{"uuid": f"{i:032x}", "versionUuid": "v1"} for i in range(start, min(start + size, total))]
    return response({"total": total, "list": items})
