import os
import discord
from discord.ext import commands

# =========================
# BOT SETUP
# =========================

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)


# =========================
# BOT READY
# =========================

@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")


# =========================
# PURGE USER MESSAGES
# =========================

@bot.command()
@commands.has_permissions(manage_messages=True)
async def purgeuser(ctx, member: discord.Member):

    # Don't let the bot delete its own command message
    try:
        await ctx.message.delete()
    except:
        pass

    total_deleted = 0

    # Check every text channel
    for channel in ctx.guild.text_channels:

        try:
            deleted_here = 0

            async for message in channel.history(limit=None):

                if message.author.id == member.id:

                    try:
                        await message.delete()
                        deleted_here += 1
                    except:
                        pass

            total_deleted += deleted_here

        except Exception as e:
            print(
                f"Could not scan #{channel.name}: {e}"
            )

    # Send result
    try:
        result = await ctx.channel.send(
            f"🧹 Deleted **{total_deleted}** messages "
            f"from **{member.display_name}**."
        )

        # Automatically remove the result after 10 seconds
        await result.delete(delay=10)

    except:
        pass


# =========================
# ERROR HANDLING
# =========================

@bot.event
async def on_command_error(ctx, error):

    if isinstance(error, commands.MissingPermissions):
        await ctx.send(
            "❌ You need **Manage Messages** permission."
        )

    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(
            "❌ Usage: `!purgeuser @user`"
        )

    elif isinstance(error, commands.MemberNotFound):
        await ctx.send(
            "❌ I couldn't find that member."
        )

    else:
        print(f"Error: {error}")


# =========================
# START BOT
# =========================

bot.run(os.environ["BOT_TOKEN"])
