import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs


SAMPLE_FILE = Path(__file__).with_name("core") / "static" / "sample.html"
SAMPLE_TIMESTAMP = b"2026-01-01T00:00:00Z"


def serve_sample(path, start_response):
    body = SAMPLE_FILE.read_bytes()
    if path == "/benchmark/":
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body = body.replace(SAMPLE_TIMESTAMP, timestamp.encode("ascii"), 1)

    start_response("200 OK", [
        ("Content-Type", "text/html; charset=utf-8"),
        ("Content-Length", str(len(body))),
    ])
    return [body]


def application(environ, start_response):
    path = environ.get("PATH_INFO", "")
    if path in {"/sample.html", "/benchmark/"}:
        return serve_sample(path, start_response)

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
