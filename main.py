"""
Telegram Admin Bot for License Management - Replit Version
Auto-runs with web server for UptimeRobot pinging
"""

import os
import sys
import asyncio
import secrets
import string
import hashlib
import threading
from pathlib import Path
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler

# Add parent directory for imports
sys.path.insert(0, str(Path(__file__).parent))

try:
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes
except ImportError:
    print("❌ Need python-telegram-bot")
    sys.exit(1)

from core.supabase_client import get_client

# ============ CONFIGURATION (from Replit Secrets) ============
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "admin123")
ADMIN_USER_IDS_STR = os.environ.get("ADMIN_USER_IDS", "")

# Parse admin IDs
ADMIN_USER_IDS = []
if ADMIN_USER_IDS_STR:
    ADMIN_USER_IDS = [int(x.strip()) for x in ADMIN_USER_IDS_STR.split(",") if x.strip()]

# ============ WEB SERVER (for UptimeRobot) ============
class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        self.wfile.write(b'Bot is running!')
    
    def log_message(self, format, *args):
        pass  # Suppress logs

def run_web_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(('0.0.0.0', port), KeepAliveHandler)
    print(f"🌐 Web server running on port {port}")
    server.serve_forever()

# ============ BOT FUNCTIONS ============
def is_admin(user_id: int) -> bool:
    if not ADMIN_USER_IDS:
        return True
    return user_id in ADMIN_USER_IDS

def generate_key_string(tier: str, duration_days: int = 30) -> str:
    tier_code = 'ULT' if tier.lower() == 'ultra' else 'PRO'
    chars = string.ascii_uppercase + string.digits
    random_part = ''.join(secrets.choice(chars) for _ in range(12))
    key = f"{tier_code}-{duration_days}D-{random_part}"
    checksum = hashlib.md5(key.encode()).hexdigest()[:4].upper()
    return f"{key}-{checksum}"

def create_key(tier: str, duration_days: int = 30) -> tuple:
    client = get_client()
    key = generate_key_string(tier, duration_days)
    
    success, result = client.rpc("rpc_admin_create_key", {
        "p_admin_pass": ADMIN_PASS,
        "p_key": key,
        "p_plan": tier.lower(),
        "p_duration_days": duration_days
    })
    
    if success and isinstance(result, dict):
        if result.get("success"):
            return True, key
        return False, result.get("error", "Unknown error")
    
    return False, f"RPC error: {result}"

async def get_my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    msg = f"""
🆔 **Thông tin của bạn**

User ID: `{user.id}`
Username: @{user.username or 'N/A'}
Tên: {user.first_name} {user.last_name or ''}

👆 Copy số ID ở trên để thêm vào ADMIN_USER_IDS
"""
    await update.message.reply_text(msg, parse_mode='Markdown')

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền truy cập")
        return
    
    help_text = """
🔑 **License Admin Bot**

**Tạo key:**
• `/pro username` - Tạo PRO key 30 ngày
• `/pro username 60` - Tạo PRO key 60 ngày
• `/ultra username` - Tạo ULTRA key 30 ngày

**Kiểm tra:**
• `/check username` - Kiểm tra user
• `/users` - Danh sách tất cả users
• `/keys` - Keys chưa sử dụng

**Ví dụ:**
`/pro john123`
→ Tạo key PRO 30 ngày cho john123
"""
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def create_pro_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    
    if not context.args:
        await update.message.reply_text("❌ Dùng: /pro <username> [days]")
        return
    
    username = context.args[0]
    days = int(context.args[1]) if len(context.args) > 1 else 30
    
    await update.message.reply_text(f"⏳ Đang tạo PRO key cho {username}...")
    
    success, result = create_key('pro', days)
    
    if success:
        msg = f"""
✅ **PRO Key Created**

👤 User: `{username}`
🔑 Key: `{result}`
📅 Days: {days}
"""
        await update.message.reply_text(msg, parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ Error: {result}")

async def create_ultra_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    
    if not context.args:
        await update.message.reply_text("❌ Dùng: /ultra <username> [days]")
        return
    
    username = context.args[0]
    days = int(context.args[1]) if len(context.args) > 1 else 30
    
    await update.message.reply_text(f"⏳ Đang tạo ULTRA key cho {username}...")
    
    success, result = create_key('ultra', days)
    
    if success:
        msg = f"""
✅ **ULTRA Key Created**

👤 User: `{username}`
🔑 Key: `{result}`
📅 Days: {days}
"""
        await update.message.reply_text(msg, parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ Error: {result}")

async def check_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    
    if not context.args:
        await update.message.reply_text("❌ Dùng: /check <username>")
        return
    
    username = context.args[0]
    client = get_client()
    
    success, result = client.rpc("rpc_admin_list_users", {"p_admin_pass": ADMIN_PASS})
    
    if not success or not isinstance(result, dict):
        await update.message.reply_text("❌ Connection error")
        return
    
    users = result.get("users", [])
    user = next((u for u in users if u.get('username', '').lower() == username.lower()), None)
    
    if user:
        plan = user.get('plan', 'base').upper()
        expires = user.get('license_expires_at', '-')
        last_login = user.get('last_login', '-')
        
        msg = f"""
👤 **User: {username}**

📦 Plan: {plan}
📅 Expires: {str(expires)[:19]}
🕐 Last login: {str(last_login)[:19]}
"""
        await update.message.reply_text(msg, parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ User not found: {username}")

async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    
    client = get_client()
    success, result = client.rpc("rpc_admin_list_users", {"p_admin_pass": ADMIN_PASS})
    
    if not success or not isinstance(result, dict):
        await update.message.reply_text("❌ Connection error")
        return
    
    users = result.get("users", [])
    
    if not users:
        await update.message.reply_text("📋 No users yet")
        return
    
    lines = ["👥 **Users List**\n"]
    for u in users[:20]:
        username = u.get('username', '?')
        plan = u.get('plan', 'base').upper()
        lines.append(f"• `{username}` - {plan}")
    
    if len(users) > 20:
        lines.append(f"\n... and {len(users) - 20} more")
    
    await update.message.reply_text('\n'.join(lines), parse_mode='Markdown')

async def list_keys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Không có quyền")
        return
    
    client = get_client()
    success, result = client.rpc("rpc_admin_list_keys", {"p_admin_pass": ADMIN_PASS})
    
    if not success or not isinstance(result, dict):
        await update.message.reply_text("❌ Connection error")
        return
    
    keys = result.get("keys", [])
    unused = [k for k in keys if not k.get('used_by')]
    
    if not unused:
        await update.message.reply_text("📋 No unused keys")
        return
    
    lines = ["🔑 **Unused Keys**\n"]
    for k in unused[:10]:
        key = k.get('key', '?')
        plan = k.get('plan', 'pro').upper()
        days = k.get('duration_days', 30)
        lines.append(f"• `{key}`\n  {plan} - {days} days\n")
    
    if len(unused) > 10:
        lines.append(f"\n... and {len(unused) - 10} more")
    
    await update.message.reply_text('\n'.join(lines), parse_mode='Markdown')

def main():
    if not BOT_TOKEN:
        print("❌ ERROR: BOT_TOKEN environment variable is required")
        print("Add it in Replit Secrets!")
        return
    
    # Start web server in background thread
    web_thread = threading.Thread(target=run_web_server, daemon=True)
    web_thread.start()
    
    print("=" * 50)
    print("🤖 License Admin Bot (Replit)")
    print("=" * 50)
    print(f"Admin IDs: {ADMIN_USER_IDS or 'All (testing)'}")
    print("Bot is running... Use UptimeRobot to keep alive!")
    print("=" * 50)
    
    # Create application
    app = Application.builder().token(BOT_TOKEN).build()
    
    # Add handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(CommandHandler("myid", get_my_id))
    app.add_handler(CommandHandler("pro", create_pro_key))
    app.add_handler(CommandHandler("ultra", create_ultra_key))
    app.add_handler(CommandHandler("check", check_user))
    app.add_handler(CommandHandler("users", list_users))
    app.add_handler(CommandHandler("keys", list_keys))
    
    # Run
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
