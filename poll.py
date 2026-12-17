"""جومانا — long polling runner (GitHub Actions).

الكود هنا في الريبو العام ده نفسه (من غير أي سر). الحالة بتتحفظ في ريبو
montage-bot الخاص على فرع tg-state، والتوكنات كلها من GitHub Secrets.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

STATE_REPO = os.environ.get("STATE_REPO", "ahmed-diab-apps/montage-bot")
STATE_REF = os.environ.get("STATE_REF", "tg-state")
GH = os.environ["GH_TOKEN"].strip()
TG = os.environ["TG_BOT_TOKEN"].strip()
RUN_SECONDS = int(os.environ.get("RUN_SECONDS", "240"))
DEPTH = int(os.environ.get("DEPTH", "0") or 0)
OWNER_ID = int(os.environ.get("OWNER_ID", "6061232257"))
API = "https://api.telegram.org/bot%s/"


def call(method, params=None, timeout=40):
    data = urllib.parse.urlencode(params or {}).encode()
    req = urllib.request.Request(API % TG + method, data=data)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def main():
    from bot.gh import GitHub
    from bot.store import GitHubStore
    from tg.service import TgService

    store = GitHubStore(GitHub(token=GH), *STATE_REPO.split("/"), STATE_REF, "state")
    ai_key = ""
    try:
        ai_key = ((store.get("tg/ai.json") or {}).get("key") or "").strip()
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"state_error": str(exc)[:200]}), flush=True)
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
        ups = res.get("result", [])
        for upd in ups:
            offset = upd["update_id"] + 1
            t0 = time.time()
            try:
                svc.handle_update(upd)
                handled += 1
                print(json.dumps({"handled": upd["update_id"], "ms": int((time.time()-t0)*1000)}), flush=True)
            except Exception as exc:  # noqa: BLE001
                print(json.dumps({"handle_error": str(exc)[:300]}), flush=True)
        if ups:
            try:
                svc.state.save()
            except Exception as exc:  # noqa: BLE001
                print(json.dumps({"save_error": str(exc)[:200]}), flush=True)
    if DEPTH > 0:
        try:
            from bot.gh import GitHub as _GH
            _GH(token=GH).request("POST", "/repos/ahmed-diab-apps/jumana-poller/actions/workflows/poll.yml/dispatches",
                                  {"ref": "main", "inputs": {"depth": str(DEPTH - 1)}})
            print(json.dumps({"chained": DEPTH - 1}), flush=True)
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"chain_error": str(exc)[:200]}), flush=True)
    print(json.dumps({"done": True, "handled": handled}), flush=True)


if __name__ == "__main__":
    main()
