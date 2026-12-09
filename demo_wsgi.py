import json
from urllib.parse import parse_qs


def application(environ, start_response):
    get_params = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)
    post_params = {}
    status = "200 OK"

    if environ.get("REQUEST_METHOD") == "POST":
        content_type = environ.get("CONTENT_TYPE", "").split(";", 1)[0]
        size = int(environ.get("CONTENT_LENGTH") or 0)
        if size > 16_384:
            status = "413 Payload Too Large"
        elif content_type == "application/x-www-form-urlencoded":
            body = environ["wsgi.input"].read(size).decode("utf-8", errors="replace")
            post_params = parse_qs(body, keep_blank_values=True)
        elif size:
            status = "415 Unsupported Media Type"

    body = json.dumps({"GET": get_params, "POST": post_params}, ensure_ascii=False, indent=2).encode("utf-8")
    start_response(status, [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(body)))])
    return [body]
