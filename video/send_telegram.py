#!/usr/bin/env python3
"""Send rendered videos to the store owner's Telegram chat (Bot API sendVideo).

Reads TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID from the environment (GitHub Actions
secrets). The token is never printed or passed on a command line, and Telegram's
response is reduced to ok / error text so no chat details reach the public log.
"""
import json
import os
import sys
import urllib.error
import urllib.request
import uuid

CAPTION = {
    "ar": "🎬 فيديو تجريبي (عينة) — المرحلة الأولى\n{name} · {price}\nللاختبار فقط، لم يُنشر في أي مكان.",
    "en": "🎬 Sample test video — Phase 1\n{name} · {price}\nFor testing only. Not published anywhere.",
}


def multipart(fields, file_field, file_path, mime):
    boundary = "----ky" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, k, v)).encode("utf-8"))
    with open(file_path, "rb") as f:
        data = f.read()
    parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n"
                  % (boundary, file_field, os.path.basename(file_path), mime)).encode("utf-8") + data + b"\r\n")
    parts.append(("--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(parts), "multipart/form-data; boundary=" + boundary


def send_video(token, chat_id, path, caption, width=1080, height=1920, duration=14):
    body, ctype = multipart({"chat_id": chat_id, "caption": caption[:1024], "supports_streaming": "true",
                             "width": str(width), "height": str(height), "duration": str(int(duration))},
                            "video", path, "video/mp4")
    req = urllib.request.Request("https://api.telegram.org/bot%s/sendVideo" % token, data=body,
                                 headers={"Content-Type": ctype}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            res = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            res = json.loads(e.read().decode("utf-8"))
        except Exception:
            res = {"ok": False, "description": "HTTP %d" % e.code}
    except urllib.error.URLError as e:
        res = {"ok": False, "description": "network error: %s" % type(e.reason).__name__}
    return bool(res.get("ok")), res.get("description", "")


def main(results_path):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        sys.exit("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID are not set.")
    with open(results_path, encoding="utf-8") as f:
        results = json.load(f)
    failed = 0
    for r in results:
        cap = CAPTION[r["lang"]].format(name=r["name"], price=r["price"])
        ok, why = send_video(token, chat, r["file"], cap, duration=r["seconds"])
        size_mb = os.path.getsize(r["file"]) / 1e6
        print("%s (%s, %.1f MB): %s" % (r["id"], r["lang"], size_mb, "sent" if ok else "FAILED - " + why))
        failed += 0 if ok else 1
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main(sys.argv[1])
