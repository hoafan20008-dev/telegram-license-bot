"""
Telegram License Admin Bot
Manages license keys for VideoApp via Supabase.
"""

import asyncio
import secrets
import string
import hashlib
from datetime import datetime

try:
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes
except ImportError:
    print("pip install python-telegram-bot")
    exit(1)

try:
    import httpx
except ImportError:
    print("pip install httpx")
    exit(1)

import os

# ============ CONFIGURATION ============
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8313129181:AAFaFUQNMG7u2DmZz7CpNtK3uxey8s7XYaM")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "admin123")
ADMIN_USER_IDS = [5943564319]

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://wztlqmizkdlxnbxxhuhd.supabase.co")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Ind6dGxxbWl6a2RseG5ieHhodWhkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjcyNzA2MDQsImV4cCI6MjA4Mjg0NjYwNH0.mQ44SP05E7zo0bYuwIjV0YuViAxqln2vTTEAz3ud_yk")
# =======================================


class SimpleSupabaseClient:
    def __init__(self, url: str, key: str):
        self.url = url.rstrip('/')
        self.headers = {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json"
        }
    
    def rpc(self, function_name: str, params: dict) -> tuple:
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(
                    f"{self.url}/rest/v1/rpc/{function_name}",
                    headers=self.headers,
                    json=params
                )
                if response.status_code == 200:
                    return True, response.json()
                return False, f"HTTP {response.status_code}: {response.text}"
        except Exception as e:
            return False, str(e)


supabase = SimpleSupabaseClient(SUPABASE_URL, SUPABASE_KEY)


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
    key = generate_key_string(tier, duration_days)
    success, result = supabase.rpc("rpc_admin_create_key", {
        "p_admin_pass": ADMIN_PASS,
        "p_key": key,
        "p_plan": tier.lower(),
        "p_duration_days": duration_days
    })
    if success and isinstance(result, dict) and result.get("success"):
        return True, key
    return False, result.get("error", str(result)) if isinstance(result, dict) else str(result)


async def get_my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        f"🆔 Your ID: `{user.id}`\nUsername: @{user.username or 'N/A'}",
        parse_mode='Markdown'
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Access denied")
        return
    
    await update.message.reply_text("""
🔑 *License Admin Bot*

• `/pro username [days]` - Create PRO key
• `/ultra username [days]` - Create ULTRA key  
• `/check username` - Check user
• `/users` - List users
• `/keys` - Unused keys
• `/myid` - Your Telegram ID
""", parse_mode='Markdown')


async def create_pro_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Access denied")
        return
    
    if not context.args:
        await update.message.reply_text("❌ Usage: /pro <username> [days]")
        return
    
    username = context.args[0]
    days = int(context.args[1]) if len(context.args) > 1 else 30
    
    success, result = create_key('pro', days)
    
    if success:
        await update.message.reply_text(
            f"✅ *PRO Key Created*\n\n👤 User: `{username}`\n🔑 Key: `{result}`\n📅 Days: {days}",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(f"❌ Error: {result}")


async def create_ultra_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Access denied")
        return
    
    if not context.args:
        await update.message.reply_text("❌ Usage: /ultra <username> [days]")
        return
    
    username = context.args[0]
    days = int(context.args[1]) if len(context.args) > 1 else 30
    
    success, result = create_key('ultra', days)
    
    if success:
        await update.message.reply_text(
            f"✅ *ULTRA Key Created*\n\n👤 User: `{username}`\n🔑 Key: `{result}`\n📅 Days: {days}",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(f"❌ Error: {result}")


async def check_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Access denied")
        return
    
    if not context.args:
        await update.message.reply_text("❌ Usage: /check <username>")
        return
    
    username = context.args[0]
    success, result = supabase.rpc("rpc_admin_list_users", {"p_admin_pass": ADMIN_PASS})
    
    if not success or not isinstance(result, dict):
        await update.message.reply_text("❌ Connection error")
        return
    
    users = result.get("users", [])
    user = next((u for u in users if u.get('username', '').lower() == username.lower()), None)
    
    if user:
        await update.message.reply_text(
            f"👤 *{username}*\n\n📦 Plan: {user.get('plan', 'base').upper()}\n"
            f"📅 Expires: {str(user.get('license_expires_at', '-'))[:19]}",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(f"❌ User not found: {username}")


async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Access denied")
        return
    
    success, result = supabase.rpc("rpc_admin_list_users", {"p_admin_pass": ADMIN_PASS})
    
    if not success or not isinstance(result, dict):
        await update.message.reply_text("❌ Connection error")
        return
    
    users = result.get("users", [])
    if not users:
        await update.message.reply_text("📋 No users yet")
        return
    
    lines = ["👥 *Users*\n"]
    for u in users[:15]:
        lines.append(f"• `{u.get('username', '?')}` - {u.get('plan', 'base').upper()}")
    
    if len(users) > 15:
        lines.append(f"\n...and {len(users) - 15} more")
    
    await update.message.reply_text('\n'.join(lines), parse_mode='Markdown')


async def list_keys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Access denied")
        return
    
    success, result = supabase.rpc("rpc_admin_list_keys", {"p_admin_pass": ADMIN_PASS})
    
    if not success or not isinstance(result, dict):
        await update.message.reply_text("❌ Connection error")
        return
    
    keys = result.get("keys", [])
    unused = [k for k in keys if not k.get('used_by')]
    
    if not unused:
        await update.message.reply_text("📋 No unused keys")
        return
    
    lines = ["🔑 *Unused Keys*\n"]
    for k in unused[:8]:
        lines.append(f"• `{k.get('key', '?')}`\n  {k.get('plan', 'pro').upper()} - {k.get('duration_days', 30)}d\n")
    
    await update.message.reply_text('\n'.join(lines), parse_mode='Markdown')


def main():
    print("🤖 License Admin Bot")
    print(f"Admin IDs: {ADMIN_USER_IDS}")
    print("Running...")
    
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(CommandHandler("myid", get_my_id))
    app.add_handler(CommandHandler("pro", create_pro_key))
    app.add_handler(CommandHandler("ultra", create_ultra_key))
    app.add_handler(CommandHandler("check", check_user))
    app.add_handler(CommandHandler("users", list_users))
    app.add_handler(CommandHandler("keys", list_keys))
    
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
