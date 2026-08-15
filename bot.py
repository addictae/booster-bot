import os
import random
import asyncio

import discord
from discord.ext import commands

# =========================
# BOT SETUP
# =========================

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


# =========================
# BOT READY
# =========================

@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")


# =========================
# YOUR EXISTING RESET NICKS
# =========================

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

    await ctx.send(
        f"✅ Reset {changed} nicknames.\n"
        f"⚠️ Failed: {failed}"
    )


# =========================
# GLASS BRIDGE GAME
# =========================

bridge_games = {}


class GlassBridge:
    def __init__(self, channel):
        self.channel = channel
        self.players = []
        self.safe_tiles = []
        self.current_row = 0
        self.turn_index = 0
        self.started = False
        self.message = None

    def create_bridge(self):
        self.safe_tiles = []

        for _ in range(10):
            self.safe_tiles.append(random.choice(["left", "right"]))

    def add_player(self, member):
        if member not in self.players:
            self.players.append(member)

    def remove_player(self, member):
        if member in self.players:
            self.players.remove(member)


# =========================
# START GAME
# =========================

@bot.command()
async def bridge(ctx):

    if ctx.channel.id in bridge_games:
        await ctx.send("🌉 There is already a Glass Bridge game in this channel!")
        return

    game = GlassBridge(ctx.channel)
    game.create_bridge()

    bridge_games[ctx.channel.id] = game

    embed = discord.Embed(
        title="🌉 GLASS BRIDGE",
        description=(
            "**A new bridge has appeared!**\n\n"
            "There are **10 rows**.\n"
            "Each row has one safe tile.\n\n"
            "👥 Players can join using:\n"
            "`!joinbridge`\n\n"
            "When everyone has joined, the host can start with:\n"
            "`!startbridge`"
        )
    )

    await ctx.send(embed=embed)


# =========================
# JOIN
# =========================

@bot.command()
async def joinbridge(ctx):

    game = bridge_games.get(ctx.channel.id)

    if not game:
        await ctx.send("❌ Start a game first with `!bridge`.")
        return

    if game.started:
        await ctx.send("❌ The game has already started!")
        return

    if ctx.author in game.players:
        await ctx.send("You're already in the game! 😂")
        return

    game.add_player(ctx.author)

    await ctx.send(
        f"✅ **{ctx.author.display_name}** joined the bridge!\n"
        f"👥 Players: **{len(game.players)}**"
    )


# =========================
# START GAME
# =========================

@bot.command()
async def startbridge(ctx):

    game = bridge_games.get(ctx.channel.id)

    if not game:
        await ctx.send("❌ No Glass Bridge game exists here.")
        return

    if game.started:
        await ctx.send("❌ The game has already started!")
        return

    if len(game.players) < 1:
        await ctx.send("❌ At least one player must join.")
        return

    game.started = True
    game.current_row = 0
    game.turn_index = 0

    await ctx.send(
        f"🌉 **THE GLASS BRIDGE BEGINS!**\n\n"
        f"👥 Players: **{len(game.players)}**\n"
        f"🪟 Rows: **10**"
    )

    await asyncio.sleep(2)

    await bridge_turn(ctx, game)


# =========================
# BRIDGE TURN
# =========================

async def bridge_turn(ctx, game):

    if len(game.players) == 0:
        await ctx.send("💀 Everyone has been eliminated!")
        bridge_games.pop(ctx.channel.id, None)
        return

    if game.current_row >= 10:

        winner_text = "\n".join(
            f"🏆 {player.mention}"
            for player in game.players
        )

        embed = discord.Embed(
            title="🏆 BRIDGE COMPLETE!",
            description=(
                "The remaining players made it across!\n\n"
                f"{winner_text}"
            )
        )

        await ctx.send(embed=embed)

        bridge_games.pop(ctx.channel.id, None)
        return

    # Make sure turn index is valid
    if game.turn_index >= len(game.players):
        game.turn_index = 0

    player = game.players[game.turn_index]

    row_number = game.current_row + 1

    embed = discord.Embed(
        title=f"🌉 GLASS BRIDGE — ROW {row_number}/10",
        description=(
            f"🎯 **{player.mention}'s turn!**\n\n"
            "Choose your tile:\n\n"
            "⬅️ **LEFT**\n"
            "➡️ **RIGHT**\n\n"
            "Type:\n"
            "`!left`\n"
            "or\n"
            "`!right`"
        )
    )

    await ctx.send(embed=embed)


# =========================
# CHOOSE TILE
# =========================

async def choose_tile(ctx, choice):

    game = bridge_games.get(ctx.channel.id)

    if not game:
        await ctx.send("❌ No Glass Bridge game is running.")
        return

    if not game.started:
        await ctx.send("❌ The game hasn't started yet.")
        return

    if len(game.players) == 0:
        return

    if game.turn_index >= len(game.players):
        game.turn_index = 0

    current_player = game.players[game.turn_index]

    if ctx.author != current_player:
        await ctx.send(
            f"⏳ It's **{current_player.display_name}**'s turn!"
        )
        return

    safe_tile = game.safe_tiles[game.current_row]

    if choice == safe_tile:

        await ctx.send(
            f"🟢 **{ctx.author.display_name}** chose "
            f"**{choice.upper()}**...\n\n"
            f"✨ SAFE TILE!\n"
            f"**Row {game.current_row + 1} cleared!**"
        )

        game.current_row += 1

        if len(game.players) > 0:
            game.turn_index = (game.turn_index + 1) % len(game.players)

        await asyncio.sleep(1)

        await bridge_turn(ctx, game)

    else:

        await ctx.send(
            f"🔴 **{ctx.author.display_name}** chose "
            f"**{choice.upper()}**...\n\n"
            "💥 **WRONG TILE!**\n"
            "You have been eliminated from this round."
        )

        game.remove_player(ctx.author)

        if len(game.players) == 0:

            await ctx.send(
                "💀 **Everyone has been eliminated!**\n"
                "The bridge wins this round."
            )

            bridge_games.pop(ctx.channel.id, None)
            return

        if game.turn_index >= len(game.players):
            game.turn_index = 0

        await asyncio.sleep(1)

        await bridge_turn(ctx, game)


# =========================
# LEFT
# =========================

@bot.command()
async def left(ctx):
    await choose_tile(ctx, "left")


# =========================
# RIGHT
# =========================

@bot.command()
async def right(ctx):
    await choose_tile(ctx, "right")


# =========================
# END GAME
# =========================

@bot.command()
async def bridgeend(ctx):

    game = bridge_games.get(ctx.channel.id)

    if not game:
        await ctx.send("❌ There isn't a Glass Bridge game running.")
        return

    bridge_games.pop(ctx.channel.id, None)

    await ctx.send("🛑 **Glass Bridge cancelled.**")


# =========================
# RUN BOT
# =========================

bot.run(os.environ["BOT_TOKEN"])
