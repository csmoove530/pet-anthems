# Pet Anthems

A Telegram bot that creates custom theme songs for your pets using Suno AI.

Upload a photo of your pet, describe their personality, and get an AI-generated anthem in seconds!

## How It Works

1. Send a photo or video of your pet to the bot
2. Describe your pet's personality and preferred music style
3. The bot generates a custom anthem using Suno AI
4. Get your pet's theme song delivered right in Telegram!

## Features

- Photo and video support
- Custom music style prompts (funk, rock, pop, classical, etc.)
- Instant delivery via Telegram
- Powered by Suno AI v4

## Setup

### Prerequisites

- Python 3.10+
- Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
- Ethereum wallet with USDC on Base network (~$0.20 per generation)

### Installation

```bash
# Clone the repo
git clone https://github.com/yourusername/pet-anthems.git
cd pet-anthems

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Edit .env with your credentials
nano .env
```

### Configuration

Edit `.env` with your credentials:

```bash
TELEGRAM_BOT_TOKEN=your_bot_token_here
WALLET_PRIVATE_KEY=your_private_key_here
```

### Running

```bash
# Load environment variables
source .env  # Or use python-dotenv

# Run the bot
python bot.py
```

## Cost

Each music generation costs approximately **$0.20 USD** paid in USDC on Base network via the x402 protocol.

Make sure your wallet has sufficient USDC balance before running the bot.

## Tech Stack

- **Telegram Bot**: python-telegram-bot
- **Music Generation**: Suno AI v4
- **Payments**: x402 protocol (USDC on Base)
- **Wallet**: eth-account for signing

## License

MIT

## Contributing

PRs welcome! Please open an issue first to discuss major changes.
