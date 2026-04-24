import os
from telethon import TelegramClient
from telethon.sessions import StringSession
from flask import Flask
from threading import Thread

# Flask must start immediately for Choreo health checks
app = Flask('')
@app.route('/')
def home(): return "Healthy"

def run(): app.run(host='0.0.0.0', port=8080)

# 1. Start Flask in a background thread
t = Thread(target=run)
t.daemon = True
t.start()

# 2. Setup Telethon with StringSession
API_ID = 33229667 
API_HASH = 'fb5c99e19523a1c11d02a7bbcce4ad31'
SESSION_STRING = os.getenv('TELEGRAM_SESSION_STRING')

# This allows the User account to bypass the "Bot Restricted" error
client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)

async def main():
    await client.start()
    print("Userbot is online and authorized!")
    await client.run_until_disconnected()

if __name__ == '__main__':
    import asyncio
    asyncio.run(main())
