#!/usr/bin/env python3
"""
Pet Anthems - Telegram bot that generates theme songs for your pets using Suno AI.

Upload a photo or video of your pet with a description, and get a custom anthem!
"""

import os
import asyncio
import logging
from typing import Optional
from telegram import Update, Message
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
    ConversationHandler,
)
from suno_client import SunoClient, SunoError

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Conversation states
WAITING_FOR_MEDIA, WAITING_FOR_PROMPT = range(2)

# Store user sessions
user_sessions: dict[int, dict] = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Send a welcome message when /start is issued."""
    welcome_text = """
🎵 *Welcome to Pet Anthems!* 🐾

I create custom theme songs for your furry (or scaly, or feathery) friends!

*How it works:*
1. Send me a photo or video of your pet
2. Tell me about their personality and vibe
3. I'll generate an epic anthem just for them!

*Commands:*
/start - Start over
/help - Show this message
/cancel - Cancel current session

Ready? Send me a pic of your pet! 📸
    """
    await update.message.reply_text(welcome_text, parse_mode="Markdown")
    return WAITING_FOR_MEDIA


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send help message."""
    help_text = """
🎵 *Pet Anthems Help* 🐾

*Tips for great anthems:*
- Clear photos work best
- Include personality details in your prompt
- Mention music styles you like (funk, rock, pop, etc.)

*Example prompts:*
- "Lazy bulldog who thinks he's royalty, baroque classical style"
- "Hyper golden retriever, upbeat pop anthem"
- "Mysterious black cat, gothic rock vibes"

*Commands:*
/start - Begin creating an anthem
/cancel - Cancel and start over
    """
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel the conversation."""
    user_id = update.effective_user.id
    if user_id in user_sessions:
        del user_sessions[user_id]

    await update.message.reply_text(
        "Cancelled! Send /start when you're ready to create another anthem. 🎵"
    )
    return ConversationHandler.END


async def receive_media(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle incoming photo or video."""
    user_id = update.effective_user.id
    message = update.message

    media_type = None
    file_id = None

    if message.photo:
        # Get the largest photo
        file_id = message.photo[-1].file_id
        media_type = "photo"
    elif message.video:
        file_id = message.video.file_id
        media_type = "video"
    elif message.animation:
        file_id = message.animation.file_id
        media_type = "animation"
    else:
        await message.reply_text(
            "Please send a photo or video of your pet! 📸🎥"
        )
        return WAITING_FOR_MEDIA

    # Store the media info
    user_sessions[user_id] = {
        "media_type": media_type,
        "file_id": file_id,
    }

    await message.reply_text(
        "Great shot! 📸\n\n"
        "Now tell me about your pet!\n\n"
        "*Include:*\n"
        "• Their name\n"
        "• Personality traits\n"
        "• Music style you want (funk, rock, pop, classical, etc.)\n\n"
        "_Example: 'Max the golden retriever, always happy and bouncy, upbeat pop anthem'_",
        parse_mode="Markdown",
    )
    return WAITING_FOR_PROMPT


async def receive_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle the prompt and generate the anthem."""
    user_id = update.effective_user.id
    prompt = update.message.text

    if user_id not in user_sessions:
        await update.message.reply_text(
            "Oops! I lost track of your session. Please send /start to begin again."
        )
        return ConversationHandler.END

    session = user_sessions[user_id]

    # Send "generating" message
    status_msg = await update.message.reply_text(
        "🎵 *Composing your pet's anthem...*\n\n"
        "This usually takes 30-60 seconds. Hang tight! 🎤",
        parse_mode="Markdown",
    )

    try:
        # Initialize Suno client
        suno = SunoClient()

        # Build the full prompt
        full_prompt = (
            f"Theme song / walk-up anthem for a pet. {prompt}. "
            "Make it catchy with a memorable hook. "
            "The song should celebrate this pet's unique personality."
        )

        # Generate the music
        result = await suno.generate(full_prompt)

        # Update status
        await status_msg.edit_text(
            f"🎉 *Your pet's anthem is ready!*\n\n"
            f"🎵 *{result['title']}*\n\n"
            f"[Listen Here]({result['audio_url']})\n\n"
            f"Share your pet's anthem with the world! 🐾",
            parse_mode="Markdown",
            disable_web_page_preview=False,
        )

        # Also send the audio file directly if possible
        try:
            await update.message.reply_audio(
                audio=result["audio_url"],
                title=result["title"],
                performer="Pet Anthems",
            )
        except Exception as e:
            logger.warning(f"Could not send audio directly: {e}")

    except SunoError as e:
        logger.error(f"Suno generation failed: {e}")
        await status_msg.edit_text(
            f"😿 Sorry, something went wrong generating the anthem.\n\n"
            f"Error: {e}\n\n"
            "Please try again with /start",
        )
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        await status_msg.edit_text(
            "😿 An unexpected error occurred. Please try again with /start"
        )

    # Clean up session
    if user_id in user_sessions:
        del user_sessions[user_id]

    return ConversationHandler.END


async def unknown_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle unknown messages outside of conversation."""
    await update.message.reply_text(
        "Send /start to create a pet anthem! 🎵🐾"
    )


def main() -> None:
    """Run the bot."""
    # Get token from environment
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN environment variable is required. "
            "Get one from @BotFather on Telegram."
        )

    # Create application
    application = Application.builder().token(token).build()

    # Set up conversation handler
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            WAITING_FOR_MEDIA: [
                MessageHandler(
                    filters.PHOTO | filters.VIDEO | filters.ANIMATION,
                    receive_media,
                ),
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    lambda u, c: u.message.reply_text("Please send a photo or video first! 📸"),
                ),
            ],
            WAITING_FOR_PROMPT: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_prompt,
                ),
                MessageHandler(
                    filters.PHOTO | filters.VIDEO,
                    lambda u, c: u.message.reply_text(
                        "I already have your pet's photo! Now describe them and the music style you want."
                    ),
                ),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("start", start),
        ],
    )

    # Add handlers
    application.add_handler(conv_handler)
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(
        MessageHandler(filters.ALL & ~filters.COMMAND, unknown_message)
    )

    # Run the bot
    logger.info("Starting Pet Anthems bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
