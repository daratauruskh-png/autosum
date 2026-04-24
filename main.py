import json
import asyncio
import re
import pandas as pd
import io
import os
from telethon import TelegramClient, events, Button
from datetime import datetime, timezone
from flask import Flask
from threading import Thread

# --- KOYEB KEEP-ALIVE SERVER ---
app = Flask('')

@app.route('/')
def home():
    return "VTAH Export Bot is Online!"

def run():
    # Koyeb uses port 8080 by default for health checks
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.daemon = True
    t.start()

# --- BOT CONFIGURATION ---
# Replace these with your actual credentials
API_ID = 33229667 
API_HASH = 'fb5c99e19523a1c11d02a7bbcce4ad31'
BOT_TOKEN = '8637134037:AAELE0U5o9jbqK37-KA3DVPFcV9ZS2bQQis' 

# Initialize the Bot Client
client = TelegramClient('bot_vta_service', API_ID, API_HASH)

# Regex pattern for extraction
PAYMENT_PATTERN = r'([៛$])([\d,.]+) paid by (.*?) \(.*?\) on (.*?) via'

@client.on(events.NewMessage(pattern='/export'))
async def export_handler(event):
    # Command format: /export 2026-04-19 2026-04-20
    parts = event.raw_text.split()
    
    if len(parts) != 3:
        await event.reply("❌ **Usage:** `/export YYYY-MM-DD YYYY-MM-DD`\nExample: `/export 2026-04-19 2026-04-20`")
        return

    start_str, end_str = parts[1], parts[2]
    
    try:
        start_dt = datetime.strptime(start_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
        end_dt = datetime.strptime(end_str, '%Y-%m-%d').replace(hour=23, minute=59, tzinfo=timezone.utc)
    except ValueError:
        await event.reply("❌ **Invalid Date Format.** Please use YYYY-MM-DD.")
        return

    status_msg = await event.reply("🔄 **Step 1:** Fetching raw data from Telegram...")

    # --- STEP 1: FETCH RAW MESSAGES TO JSON ARRAY ---
    raw_messages_array = []
    # Note: Bot MUST be Admin to use iter_messages in groups
    async for msg in client.iter_messages(event.chat_id, offset_date=end_dt):
        if msg.date < start_dt:
            break
        if msg.text:
            raw_messages_array.append({
                "id": msg.id,
                "date": msg.date.isoformat(),
                "sender_id": msg.sender_id,
                "text": msg.text
            })

    if not raw_messages_array:
        await status_msg.edit("⚠️ No transaction messages found in that range.")
        return

    await status_msg.edit(f"📊 **Step 2:** Analyzing {len(raw_messages_array)} entries...")

    # --- STEP 2: ANALYZE JSON ARRAY FOR EXCEL ---
    extracted_rows = []
    for entry in raw_messages_array:
        text = entry.get('text', '')
        match = re.search(PAYMENT_PATTERN, text)
        
        if match:
            currency_sym = match.group(1)
            val = float(match.group(2).replace(',', ''))
            name = match.group(3)
            time_label = match.group(4)
            
            riel = val if currency_sym == '៛' else None
            usd = val if currency_sym == '$' else None
            
            extracted_rows.append({
                "Date/Time": time_label,
                "Sender Name": name,
                "Amount (Riel)": riel,
                "Amount (USD)": usd,
                "Message ID": entry.get('id')
            })

    if not extracted_rows:
        await status_msg.edit("❌ No payment patterns matched the data.")
        return

    # --- STEP 3: CREATE EXCEL ---
    df = pd.DataFrame(extracted_rows)
    df = df[["Date/Time", "Sender Name", "Amount (Riel)", "Amount (USD)", "Message ID"]]

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Transactions')
    output.seek(0)

    # --- STEP 4: DELIVER FILE ---
    filename = f"VTAH_Report_{start_str}_{end_str}.xlsx"
    # Send to the user who requested it
    await client.send_file(
        event.chat_id, 
        output, 
        caption=f"✅ **Report Generated!**\n📅 {start_str} to {end_str}\n💰 Total Transactions: {len(extracted_rows)}", 
        file_name=filename
    )
    await status_msg.delete()

async def main():
    keep_alive() # Start Flask server for Koyeb
    await client.start(bot_token=BOT_TOKEN)
    print("Bot is running on Koyeb...")
    await client.run_until_disconnected()

if __name__ == '__main__':
    loop = asyncio.get_event_loop()
    loop.run_until_complete(main())