import os
import json
import logging
from datetime import datetime
from typing import Dict, Optional

import requests
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

# ============ LOGGING SETUP ============
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ============ CONFIGURATION ============
load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_ID'))
API_URL = os.getenv('API_URL')
API_KEY = os.getenv('API_KEY')
ADMIN_CONTACT = os.getenv('ADMIN_CONTACT')
GROUP_ID = int(os.getenv('GROUP_ID', 0))
GROUP_LINK = os.getenv('GROUP_LINK', 'https://t.me/your_group')

# ============ DATABASE MANAGEMENT ============
DB_FILE = 'database.json'

def load_database():
    try:
        with open(DB_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {
            'permissions': [],
            'blocked_users': {},
            'orders': {},
            'order_counter': 0
        }

def save_database(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

db = load_database()

# ============ HELPER FUNCTIONS ============
def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID

def has_permission(user_id: int) -> bool:
    return is_admin(user_id) or user_id in db['permissions']

def is_allowed_chat(chat_id: int) -> bool:
    if chat_id > 0:
        return True
    return chat_id == GROUP_ID

def generate_order_id() -> str:
    db['order_counter'] += 1
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    return f"FF-{timestamp}-{db['order_counter']:04d}"

def call_like_api(uid: str, region: str) -> Optional[Dict]:
    try:
        url = f"{API_URL}?uid={uid}&server_name={region}&key={API_KEY}"
        response = requests.get(url, timeout=30)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"API Error: {response.status_code}")
            return None
    except Exception as e:
        logger.error(f"API Call Error: {e}")
        return None

def bold(text: str) -> str:
    return f"*{text}*"

# ============ HELP COMMAND ============
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_allowed_chat(chat_id):
        await update.message.reply_text(
            f"{bold('⛔ Not allowed here')}",
            parse_mode='Markdown'
        )
        return
    
    if not has_permission(user_id):
        keyboard = [
            [InlineKeyboardButton("👥 Join Group", url=GROUP_LINK)],
            [InlineKeyboardButton("📞 Contact Admin", url=ADMIN_CONTACT)]
        ]
        await update.message.reply_text(
            f"{bold('⛔ Access Denied')}\n\nContact admin for permission.",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    await update.message.reply_text(
        f"{bold('📌 Commands')}\n\n"
        f"`/block bd 5682151559` - Block user\n"
        f"`/unblock bd 5682151559` - Unblock user\n"
        f"`/status FF-xxxxxxxx-xxxx` - Check status\n"
        f"`/help` - Show this menu\n\n"
        f"{bold('Example:')} `/block bd 5682151559`",
        parse_mode='Markdown'
    )

# ============ COMMAND HANDLERS ============

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_allowed_chat(chat_id):
        await update.message.reply_text(
            f"{bold('⛔ Not allowed here')}",
            parse_mode='Markdown'
        )
        return
    
    if has_permission(user_id):
        await update.message.reply_text(
            f"{bold('🔥 Block Attack System')}\n\n"
            f"✅ Active\n"
            f"👑 `{user_id}`\n\n"
            f"Type `/help` for commands.",
            parse_mode='Markdown'
        )
    else:
        keyboard = [
            [InlineKeyboardButton("👥 Join Group", url=GROUP_LINK)],
            [InlineKeyboardButton("📞 Contact Admin", url=ADMIN_CONTACT)]
        ]
        await update.message.reply_text(
            f"{bold('⛔ Access Denied')}\n\nContact admin for permission.",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

async def allow_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_allowed_chat(chat_id):
        await update.message.reply_text(f"{bold('⛔ Not allowed here')}", parse_mode='Markdown')
        return
    
    if not is_admin(user_id):
        await update.message.reply_text(f"{bold('⛔ Admin only')}", parse_mode='Markdown')
        return
    
    if not context.args:
        await update.message.reply_text(f"{bold('Usage:')} /allow 123456789", parse_mode='Markdown')
        return
    
    try:
        target_id = int(context.args[0])
        if target_id not in db['permissions']:
            db['permissions'].append(target_id)
            save_database(db)
            await update.message.reply_text(
                f"{bold('✅ Permission granted')}\n\n"
                f"User ID: `{target_id}`",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                f"{bold('ℹ️ Already has permission')}\n\n"
                f"User ID: `{target_id}`",
                parse_mode='Markdown'
            )
    except ValueError:
        await update.message.reply_text(f"{bold('❌ Invalid ID')}", parse_mode='Markdown')

async def disallow_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_allowed_chat(chat_id):
        await update.message.reply_text(f"{bold('⛔ Not allowed here')}", parse_mode='Markdown')
        return
    
    if not is_admin(user_id):
        await update.message.reply_text(f"{bold('⛔ Admin only')}", parse_mode='Markdown')
        return
    
    if not context.args:
        await update.message.reply_text(f"{bold('Usage:')} /disallow 123456789", parse_mode='Markdown')
        return
    
    try:
        target_id = int(context.args[0])
        if target_id in db['permissions']:
            db['permissions'].remove(target_id)
            save_database(db)
            await update.message.reply_text(
                f"{bold('✅ Permission removed')}\n\n"
                f"User ID: `{target_id}`",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                f"{bold('ℹ️ No permission found')}\n\n"
                f"User ID: `{target_id}`",
                parse_mode='Markdown'
            )
    except ValueError:
        await update.message.reply_text(f"{bold('❌ Invalid ID')}", parse_mode='Markdown')

async def block_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_allowed_chat(chat_id):
        await update.message.reply_text(f"{bold('⛔ Not allowed here')}", parse_mode='Markdown')
        return
    
    if not has_permission(user_id):
        await update.message.reply_text(f"{bold('⛔ Access Denied')}", parse_mode='Markdown')
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            f"{bold('Usage:')} /block bd 5682151559",
            parse_mode='Markdown'
        )
        return
    
    region = context.args[0].lower()
    uid = context.args[1]
    
    if uid in db['blocked_users'] and db['blocked_users'][uid]['status'] == 'blocked':
        await update.message.reply_text(
            f"{bold('⚠️ Already blocked')} `{uid}`",
            parse_mode='Markdown'
        )
        return
    
    waiting = await update.message.reply_text(f"{bold('⏳ Processing...')}", parse_mode='Markdown')
    
    result = call_like_api(uid, region)
    
    if not result or result.get('status') != 2:
        await waiting.edit_text(
            f"{bold('❌ Failed')}\n\nCheck UID & region.",
            parse_mode='Markdown'
        )
        return
    
    order_id = generate_order_id()
    name = result.get('PlayerNickname', 'Unknown')
    before = result.get('LikesbeforeCommand', 0)
    after = result.get('LikesafterCommand', 0)
    sent = result.get('LikesGivenByAPI', 0)
    
    db['blocked_users'][uid] = {
        'region': region,
        'order_id': order_id,
        'status': 'blocked',
        'started_at': datetime.now().isoformat()
    }
    
    db['orders'][order_id] = {
        'uid': uid,
        'region': region,
        'player_nickname': name,
        'likes_before': before,
        'likes_after': after,
        'likes_given': sent,
        'total_calls': 1,
        'failed_calls': 0,
        'status': 'active',
        'started_at': datetime.now().isoformat()
    }
    
    save_database(db)
    
    await waiting.edit_text(
        f"{bold('✅ BLOCK SUCCESSFUL')}\n\n"
        f"👤 *Name:* {name}\n"
        f"🆔 *UID:* `{uid}`\n"
        f"🌍 *Region:* `{region.upper()}`\n"
        f"📌 *Order ID:* `{order_id}`\n\n"
        f"📊 *Likes:* {before} → {after}\n\n"
        f"🔄 *Auto-blocking active*",
        parse_mode='Markdown'
    )

async def unblock_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_allowed_chat(chat_id):
        await update.message.reply_text(f"{bold('⛔ Not allowed here')}", parse_mode='Markdown')
        return
    
    if not has_permission(user_id):
        await update.message.reply_text(f"{bold('⛔ Access Denied')}", parse_mode='Markdown')
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            f"{bold('Usage:')} /unblock bd 5682151559",
            parse_mode='Markdown'
        )
        return
    
    region = context.args[0].lower()
    uid = context.args[1]
    
    if uid not in db['blocked_users'] or db['blocked_users'][uid]['status'] != 'blocked':
        await update.message.reply_text(
            f"{bold('ℹ️ Not blocked')} `{uid}`",
            parse_mode='Markdown'
        )
        return
    
    order_id = db['blocked_users'][uid]['order_id']
    db['blocked_users'][uid]['status'] = 'unblocked'
    db['orders'][order_id]['status'] = 'stopped'
    db['orders'][order_id]['stopped_at'] = datetime.now().isoformat()
    save_database(db)
    
    await update.message.reply_text(
        f"{bold('✅ UNBLOCK SUCCESSFUL')}\n\n"
        f"🆔 *UID:* `{uid}`\n"
        f"🌍 *Region:* `{region.upper()}`\n"
        f"📌 *Order ID:* `{order_id}`\n\n"
        f"🛑 *Auto-blocking stopped*",
        parse_mode='Markdown'
    )

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_allowed_chat(chat_id):
        await update.message.reply_text(f"{bold('⛔ Not allowed here')}", parse_mode='Markdown')
        return
    
    if not has_permission(user_id):
        await update.message.reply_text(f"{bold('⛔ Access Denied')}", parse_mode='Markdown')
        return
    
    if not context.args:
        await update.message.reply_text(
            f"{bold('Usage:')} /status FF-xxxxxxxx-xxxx",
            parse_mode='Markdown'
        )
        return
    
    order_id = context.args[0]
    
    if order_id not in db['orders']:
        await update.message.reply_text(
            f"{bold('❌ Order not found')}",
            parse_mode='Markdown'
        )
        return
    
    order = db['orders'][order_id]
    status = "🟢 Active" if order.get('status') == 'active' else "🔴 Stopped"
    
    await update.message.reply_text(
        f"{bold('📊 ORDER STATUS')}\n\n"
        f"👤 *Name:* {order.get('player_nickname', 'Unknown')}\n"
        f"🆔 *UID:* `{order.get('uid', 'Unknown')}`\n"
        f"🌍 *Region:* `{order.get('region', 'Unknown').upper()}`\n"
        f"📌 *Order ID:* `{order_id}`\n"
        f"📌 *Status:* {status}\n"
        f"🔄 *Total Calls:* {order.get('total_calls', 0)}\n"
        f"❌ *Failed:* {order.get('failed_calls', 0)}\n\n"
        f"🕐 *Started:* {order.get('started_at', 'Unknown')[:19]}",
        parse_mode='Markdown'
    )

# ============ SCHEDULED TASK ============
async def scheduled_block_task():
    logger.info("🔄 Running scheduled block task...")
    
    for uid, data in db['blocked_users'].items():
        if data['status'] == 'blocked':
            region = data['region']
            order_id = data['order_id']
            
            result = call_like_api(uid, region)
            
            if result and result.get('status') == 2:
                order = db['orders'].get(order_id)
                if order:
                    order['total_calls'] = order.get('total_calls', 0) + 1
                    order['likes_after'] = result.get('LikesafterCommand', 0)
                    order['likes_before'] = result.get('LikesbeforeCommand', 0)
                    order['likes_given'] = result.get('LikesGivenByAPI', 0)
                    order['player_nickname'] = result.get('PlayerNickname', 'Unknown')
                    save_database(db)
                    logger.info(f"✅ Block successful for UID: {uid}")
            else:
                order = db['orders'].get(order_id)
                if order:
                    order['total_calls'] = order.get('total_calls', 0) + 1
                    order['failed_calls'] = order.get('failed_calls', 0) + 1
                    save_database(db)
                    logger.warning(f"❌ Block failed for UID: {uid}")

async def post_init(application: Application):
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        scheduled_block_task,
        trigger=IntervalTrigger(minutes=1),
        id='block_task',
        replace_existing=True
    )
    scheduler.start()
    logger.info("🔄 Scheduler started!")

# ============ MAIN FUNCTION ============
def main():
    application = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("allow", allow_command))
    application.add_handler(CommandHandler("disallow", disallow_command))
    application.add_handler(CommandHandler("block", block_command))
    application.add_handler(CommandHandler("unblock", unblock_command))
    application.add_handler(CommandHandler("status", status_command))
    
    logger.info("🚀 Bot started!")
    logger.info(f"📌 Group ID: {GROUP_ID}")
    logger.info(f"📌 Admin ID: {ADMIN_ID}")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()