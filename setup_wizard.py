import json, os
from pyrogram.types import Message

from cpengine import settings, endpoints

ADMIN_ID = int(os.environ["TG_ADMIN_ID"]) if os.environ.get("TG_ADMIN_ID") else None

def is_admin(uid: int) -> bool:
    if ADMIN_ID is None:
        return True
    return uid == ADMIN_ID

SETUP_STATE: dict[int, dict] = {}

QUESTION_KEYS = [
    "base_url", "send_otp", "verify_otp", "refresh_token",
    "org_batches", "enrolled", "batch_detail", "batch_content", "item_detail",
]

PROMPTS = {
    "base_url":      "Send the **API base URL**\nExample: `https://api.classplusapp.com`\n\nSend `skip` for the default.",
    "send_otp":      "Send the **SEND_OTP** endpoint path\nExample: `/v1/auth/otp/send`",
    "verify_otp":    "Send the **VERIFY_OTP** endpoint path\nExample: `/v1/auth/otp/verify`",
    "refresh_token": "Send the **REFRESH_TOKEN** endpoint path (or `skip`)",
    "org_batches":   "Send the **ORG_BATCHES** endpoint — include `{org_code}`\nExample: `/v1/org/{org_code}/batches`",
    "enrolled":      "Send the **ENROLLED** endpoint path (or `skip`)",
    "batch_detail":  "Send the **BATCH_DETAIL** endpoint — include `{batch_id}` (or `skip`)",
    "batch_content": "Send the **BATCH_CONTENT** endpoint — include `{batch_id}`",
    "item_detail":   "Send the **ITEM_DETAIL** endpoint — include `{item_id}`",
}

async def cmd_setup(client, msg: Message):
    if not is_admin(msg.from_user.id):
        await msg.reply_text("Only the admin can run this command.")
        return
    SETUP_STATE[msg.from_user.id] = {"stage": "intro", "index": 0, "data": {}}
    await msg.reply_text(
        "🔧 **Setup Wizard**\n\n"
        "I'll ask for the API base URL and endpoint paths one at a time.\n"
        "Send the paths captured from **your own** Classplus session.\n\n"
        "Send any text to begin. /cancel to abort."
    )

async def handle_setup(msg: Message) -> bool:
    uid = msg.from_user.id
    st = SETUP_STATE.get(uid)
    if not st:
        return False

    if st["stage"] == "intro":
        st["stage"] = "question"
        st["index"] = 0
        await msg.reply_text(PROMPTS[QUESTION_KEYS[0]])
        return True

    if st["stage"] == "question":
        key = QUESTION_KEYS[st["index"]]
        raw = msg.text.strip()
        st["data"][key] = None if raw.lower() == "skip" else raw
        st["index"] += 1

        if st["index"] >= len(QUESTION_KEYS):
            st["stage"] = "headers"
            await msg.reply_text(
                "Next: send **DEFAULT_HEADERS** as JSON\n"
                'Example: `{"User-Agent": "Classplus/1.0", "Accept": "application/json"}`\n\n'
                "Send `skip` if not needed."
            )
            return True

        await msg.reply_text(PROMPTS[QUESTION_KEYS[st["index"]]])
        return True

    if st["stage"] == "headers":
        raw = msg.text.strip()
        headers = {}
        if raw.lower() != "skip":
            try:
                headers = json.loads(raw)
            except Exception:
                await msg.reply_text("Invalid JSON — try again, or send `skip`.")
                return True
        st["data"]["default_headers"] = headers
        st["stage"] = "fields"
        await msg.reply_text(
            "Optional last step: send **field path overrides** as JSON, or `skip`.\n\n"
            "Use this only if the API returns different field names than expected.\n"
            'Example: `{"field_chapters": ["modules"], "field_items": ["lessons"], "field_batches": ["result.items"]}`'
        )
        return True

    if st["stage"] == "fields":
        raw = msg.text.strip()
        if raw.lower() != "skip":
            try:
                overrides = json.loads(raw)
                if not isinstance(overrides, dict):
                    raise ValueError("must be an object")
            except Exception as e:
                await msg.reply_text(f"Invalid JSON ({e}). Try again, or send `skip`.")
                return True
            st["data"].update(overrides)

        cfg = settings.load()
        for k, v in st["data"].items():
            if v is not None:
                cfg[k] = v
        settings.save(cfg)

        endpoints.reload()
        SETUP_STATE.pop(uid, None)

        await msg.reply_text(
            "✅ **Setup complete!**\n\n"
            "Config saved to `.bot_config.json` and reloaded.\n"
            "Users can now send /start.\n\n"
            "Send /status to inspect."
        )
        return True

    return False

def cancel_setup(uid: int):
    SETUP_STATE.pop(uid, None)