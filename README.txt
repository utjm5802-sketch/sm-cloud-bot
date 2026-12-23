SM CLOUD Telegram Bot (starter)

Files:
- bot.py: bot source code
- requirements.txt: Python dependencies
- .env.example: names of required secrets

Setup in Replit:
1. Upload these project files to a Python Repl.
2. In Replit, open Tools/Secrets (lock icon) and add BOT_TOKEN and ADMIN_ID.
3. Set BOT_TOKEN to the token from @BotFather.
4. Set ADMIN_ID to your own numeric Telegram user ID.
5. Install packages: pip install -r requirements.txt
6. Run: python bot.py

Admin commands in Telegram:
/orders
/approve ORDER_ID
/reject ORDER_ID reason

Important: Product prices are sample placeholders. Update PRODUCTS in bot.py before use.
Never ask customers for passwords, OTPs, API keys, or provider login credentials.
