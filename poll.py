"""جومانا — long polling runner.

بيجيب كود البوت من الريبو الخاص (مش منشور هنا)، وبيشغّل getUpdates لفترة
محددة. التوكنات كلها من GitHub Secrets.
"""
import io
import json
import os
import sys
import tarfile
import time
import urllib.parse
import urllib.request

BOT_REPO = os.environ.get("BOT_REPO", "ahmed-diab-apps/montage-bot")
GH = os.environ["GH_TOKEN"].strip()
TG = os.environ["TG_BOT_TOKEN"].strip()
RUN_SECONDS = int(os.environ.get("RUN_SECONDS", "240"))
OWNER_ID = int(os.environ.get("OWNER_ID", "6061232257"))
API = "https://api.telegram.org/bot%s/"


def gh_get(url):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + GH,
                                               "Accept": "application/vnd.github+json",
                                               "User-Agent": "jumana-poller"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def fetch_bot_code(dest="/tmp/bot"):
    os.makedirs(dest, exist_ok=True)
    raw = gh_get("https://api.github.com/repos/%s/tarball/main" % BOT_REPO)
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        tf.extractall(dest)
    return os.path.join(dest, os.listdir(dest)[0])


def call(method, params=None, timeout=40):
    data = urllib.parse.urlencode(params or {}).encode()
    req = urllib.request.Request(API % TG + method, data=data)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def main():
    root = fetch_bot_code()
    sys.path.insert(0, root)
    os.environ.setdefault("GITHUB_REPO", BOT_REPO)
    from bot.gh import GitHub
    from bot.store import GitHubStore
    from tg.service import TgService

    store = GitHubStore(GitHub(token=GH), *BOT_REPO.split("/"), "tg-state", "state")
    ai_key = ""
    try:
        ai_key = ((store.get("tg/ai.json") or {}).get("key") or "").strip()
    except Exception:  # noqa: BLE001
        pass
    svc = TgService(token=TG, store=store, owner_id=OWNER_ID, owner_name="أحمد",
                    groq_key=ai_key, autostart=False, profile=False)
    started = time.time()
    offset = None
    handled = 0
    print(json.dumps({"start": True, "seconds": RUN_SECONDS}), flush=True)
    while time.time() - started < RUN_SECONDS:
        params = {"timeout": 25, "limit": 20,
                  "allowed_updates": json.dumps(["message", "edited_message",
                                                 "callback_query", "my_chat_member",
                                                 "chat_member", "chat_join_request",
                                                 "inline_query"])}
        if offset is not None:
            params["offset"] = offset
        res = call("getUpdates", params, timeout=35)
        if not res.get("ok"):
            print(json.dumps({"error": res.get("description") or res.get("error")}), flush=True)
            time.sleep(3)
            continue
        for upd in res.get("result", []):
            offset = upd["update_id"] + 1
            try:
                svc.handle_update(upd)
                handled += 1
            except Exception as exc:  # noqa: BLE001
                print(json.dumps({"handle_error": str(exc)[:200]}), flush=True)
        if handled:
            try:
                svc.state.save()
            except Exception:  # noqa: BLE001
                pass
    print(json.dumps({"done": True, "handled": handled}), flush=True)


if __name__ == "__main__":
    main()
