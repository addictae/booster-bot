import os
import discord
from discord.ext import commands

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")

@bot.command()
@commands.has_permissions(manage_nicknames=True)
async def resetnicks(ctx):
    changed = 0
    failed = 0

    for member in ctx.guild.members:
        try:
            if member.nick is not None:
                await member.edit(nick=None)
                changed += 1
        except:
            failed += 1

    await ctx.send(f"✅ Reset {changed} nicknames.\n⚠️ Failed: {failed}")

bot.run(os.environ["BOT_TOKEN"])