"""
Telegram License Bot - Standalone Version for Replit
All credentials hardcoded - just run and it works!
"""

import secrets
import string
import hashlib

try:
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes
except ImportError:
    import subprocess
    subprocess.run(["pip", "install", "python-telegram-bot", "httpx"])
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes

import httpx

# ========== CREDENTIALS (HARDCODED) ==========
BOT_TOKEN = "8313129181:AAFaFUQNMG7u2DmZz7CpNtK3uxey8s7XYaM"
ADMIN_PASS = "admin123"
ADMIN_USER_IDS = [5943564319]
SUPABASE_URL = "https://wztlqmizkdlxnbxxhuhd.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Ind6dGxxbWl6a2RseG5ieHhodWhkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjcyNzA2MDQsImV4cCI6MjA4Mjg0NjYwNH0.mQ44SP05E7zo0bYuwIjV0YuViAxqln2vTTEAz3ud_yk"
# =============================================


def supabase_rpc(function_name: str, params: dict) -> tuple:
    """Call Supabase RPC function."""
    try:
        headers = {
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {SUPABASE_KEY}",
            "Content-Type": "application/json"
        }
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{SUPABASE_URL}/rest/v1/rpc/{function_name}",
                headers=headers,
                json=params
            )
            if response.status_code == 200:
                return True, response.json()
            return False, f"HTTP {response.status_code}: {response.text}"
    except Exception as e:
        return False, str(e)


def is_admin(user_id: int) -> bool:
    return not ADMIN_USER_IDS or user_id in ADMIN_USER_IDS


def generate_key(tier: str, days: int = 30) -> str:
    code = 'ULT' if tier.lower() == 'ultra' else 'PRO'
    chars = string.ascii_uppercase + string.digits
    rand = ''.join(secrets.choice(chars) for _ in range(12))
    key = f"{code}-{days}D-{rand}"
    check = hashlib.md5(key.encode()).hexdigest()[:4].upper()
    return f"{key}-{check}"


def create_key(tier: str, days: int = 30) -> tuple:
    key = generate_key(tier, days)
    ok, res = supabase_rpc("rpc_admin_create_key", {
        "p_admin_pass": ADMIN_PASS,
        "p_key": key,
        "p_plan": tier.lower(),
        "p_duration_days": days
    })
    if ok and isinstance(res, dict) and res.get("success"):
        return True, key
    return False, res.get("error", str(res)) if isinstance(res, dict) else str(res)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    await update.message.reply_text("""
🔑 *License Admin Bot*

• `/pro username [days]` - Tạo PRO key
• `/ultra username [days]` - Tạo ULTRA key
• `/check username` - Kiểm tra user
• `/users` - Danh sách users
• `/keys` - Keys chưa dùng
• `/myid` - Telegram ID của bạn
""", parse_mode='Markdown')


async def cmd_myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    await update.message.reply_text(f"🆔 ID: `{u.id}`", parse_mode='Markdown')


async def cmd_pro(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    if not context.args:
        await update.message.reply_text("❌ /pro <username> [days]")
        return
    user = context.args[0]
    days = int(context.args[1]) if len(context.args) > 1 else 30
    ok, key = create_key('pro', days)
    if ok:
        await update.message.reply_text(f"✅ *PRO Key*\n\n👤 `{user}`\n🔑 `{key}`\n📅 {days} ngày", parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ Lỗi: {key}")


async def cmd_ultra(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    if not context.args:
        await update.message.reply_text("❌ /ultra <username> [days]")
        return
    user = context.args[0]
    days = int(context.args[1]) if len(context.args) > 1 else 30
    ok, key = create_key('ultra', days)
    if ok:
        await update.message.reply_text(f"✅ *ULTRA Key*\n\n👤 `{user}`\n🔑 `{key}`\n📅 {days} ngày", parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ Lỗi: {key}")


async def cmd_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    if not context.args:
        await update.message.reply_text("❌ /check <username>")
        return
    username = context.args[0]
    ok, res = supabase_rpc("rpc_admin_list_users", {"p_admin_pass": ADMIN_PASS})
    if not ok:
        await update.message.reply_text("❌ Lỗi kết nối")
        return
    users = res.get("users", []) if isinstance(res, dict) else []
    user = next((u for u in users if u.get('username', '').lower() == username.lower()), None)
    if user:
        await update.message.reply_text(
            f"👤 *{username}*\n📦 {user.get('plan', 'base').upper()}\n📅 {str(user.get('license_expires_at', '-'))[:19]}",
            parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ Không tìm thấy: {username}")


async def cmd_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    ok, res = supabase_rpc("rpc_admin_list_users", {"p_admin_pass": ADMIN_PASS})
    if not ok:
        await update.message.reply_text("❌ Lỗi kết nối")
        return
    users = res.get("users", []) if isinstance(res, dict) else []
    if not users:
        await update.message.reply_text("📋 Chưa có user")
        return
    lines = ["👥 *Users*\n"]
    for u in users[:15]:
        lines.append(f"• `{u.get('username', '?')}` - {u.get('plan', 'base').upper()}")
    await update.message.reply_text('\n'.join(lines), parse_mode='Markdown')


async def cmd_keys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    ok, res = supabase_rpc("rpc_admin_list_keys", {"p_admin_pass": ADMIN_PASS})
    if not ok:
        await update.message.reply_text("❌ Lỗi kết nối")
        return
    keys = res.get("keys", []) if isinstance(res, dict) else []
    unused = [k for k in keys if not k.get('used_by')]
    if not unused:
        await update.message.reply_text("📋 Không có key chưa dùng")
        return
    lines = ["🔑 *Keys chưa dùng*\n"]
    for k in unused[:10]:
        lines.append(f"• `{k.get('key', '?')}`")
    await update.message.reply_text('\n'.join(lines), parse_mode='Markdown')


def main():
    print("🤖 License Bot Starting...")
    print(f"Admin IDs: {ADMIN_USER_IDS}")
    
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_start))
    app.add_handler(CommandHandler("myid", cmd_myid))
    app.add_handler(CommandHandler("pro", cmd_pro))
    app.add_handler(CommandHandler("ultra", cmd_ultra))
    app.add_handler(CommandHandler("check", cmd_check))
    app.add_handler(CommandHandler("users", cmd_users))
    app.add_handler(CommandHandler("keys", cmd_keys))
    
    print("✅ Bot running!")
    app.run_polling()


if __name__ == "__main__":
    main()
