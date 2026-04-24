import os
import json
import asyncio
import re
import pandas as pd
import io
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from datetime import datetime, timezone
from flask import Flask
from threading import Thread

# --- DUMMY WEB SERVER FOR CHOREO HEALTH CHECK ---
app = Flask('')
@app.route('/')
def home(): return "Bot is Online"

def run(): app.run(host='0.0.0.0', port=8080)
def keep_alive():
    t = Thread(target=run)
    t.daemon = True
    t.start()

# --- BOT CONFIGURATION ---
API_ID = 33229667 
API_HASH = 'fb5c99e19523a1c11d02a7bbcce4ad31'
# This pulls the string from Choreo's settings instead of hardcoding it
SESSION_STRING = os.getenv('TELEGRAM_SESSION_STRING')

# Start as a User using the string key
client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)

PAYMENT_PATTERN = r'([៛$])([\d,.]+) paid by (.*?) \(.*?\) on (.*?) via'

@client.on(events.NewMessage(pattern=r'\.export excel'))
async def export_excel_handler(event):
    parts = event.raw_text.split()
    if len(parts) != 4:
        await event.reply("❌ Use: `.export excel 2026-04-19 2026-04-20`")
        return

    start_str, end_str = parts[2], parts[3]
    try:
        start_dt = datetime.strptime(start_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
        end_dt = datetime.strptime(end_str, '%Y-%m-%d').replace(hour=23, minute=59, tzinfo=timezone.utc)
    except ValueError:
        await event.reply("❌ Format: YYYY-MM-DD")
        return

    # User accounts CAN use GetHistory (iter_messages)
    messages_array = []
    async for msg in client.iter_messages(event.chat_id, offset_date=end_dt):
        if msg.date < start_dt: break
        if msg.text:
            messages_array.append({"id": msg.id, "text": msg.text})

    extracted_rows = []
    for entry in messages_array:
        match = re.search(PAYMENT_PATTERN, entry['text'])
        if match:
            currency, val, name, time_label = match.groups()
            val_num = float(val.replace(',', ''))
            extracted_rows.append({
                "Date/Time": time_label,
                "Sender Name": name,
                "Amount (Riel)": val_num if currency == '៛' else None,
                "Amount (USD)": val_num if currency == '$' else None,
                "ID": entry['id']
            })

    if not extracted_rows:
        await event.reply("No payments found.")
        return

    df = pd.DataFrame(extracted_rows)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    output.seek(0)

    await client.send_file('me', output, caption=f"Report: {start_str} to {end_str}", file_name=f"VTAH_{start_str}.xlsx")
    await event.reply("Done! Check your Saved Messages.")

async def main():
    keep_alive()
    await client.start() # No phone number needed here because of the StringSession
    await client.run_until_disconnected()

if __name__ == '__main__':
    asyncio.run(main())
