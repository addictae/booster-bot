import os
import random
import sqlite3
from datetime import datetime, date

import discord
from discord.ext import commands


# =========================================================
# BOT SETUP
# =========================================================

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


# =========================================================
# DATABASE
# =========================================================

db = sqlite3.connect("bot_data.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    xp INTEGER DEFAULT 0,
    reputation INTEGER DEFAULT 0,
    wins INTEGER DEFAULT 0,
    challenges INTEGER DEFAULT 0,
    goals TEXT DEFAULT ''
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS presets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    category TEXT,
    link TEXT,
    added_by INTEGER
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS challenges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    description TEXT,
    created_at TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS battles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER,
    creator_id INTEGER,
    description TEXT,
    submissions INTEGER DEFAULT 0,
    active INTEGER DEFAULT 1
)
""")

db.commit()


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def create_user(user_id):
    cursor.execute(
        "INSERT OR IGNORE INTO users (user_id) VALUES (?)",
        (user_id,)
    )
    db.commit()


def get_user(user_id):
    create_user(user_id)

    cursor.execute(
        "SELECT xp, reputation, wins, challenges, goals FROM users WHERE user_id=?",
        (user_id,)
    )

    return cursor.fetchone()


def add_xp(user_id, amount):
    create_user(user_id)

    cursor.execute(
        "UPDATE users SET xp = xp + ? WHERE user_id=?",
        (amount, user_id)
    )

    db.commit()


def level_from_xp(xp):
    return xp // 100 + 1


def rank_name(level):
    if level >= 50:
        return "👑 Legend"
    elif level >= 30:
        return "🔥 Elite Editor"
    elif level >= 20:
        return "💎 Pro Editor"
    elif level >= 10:
        return "⚡ Advanced Editor"
    elif level >= 5:
        return "🎬 Editor"
    else:
        return "🌱 Beginner"


# =========================================================
# READY
# =========================================================

@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")


# =========================================================
# PROFILE
# =========================================================

@bot.command()
async def profile(ctx, member: discord.Member = None):

    member = member or ctx.author

    xp, reputation, wins, challenges, goals = get_user(member.id)

    level = level_from_xp(xp)
    rank = rank_name(level)

    embed = discord.Embed(
        title=f"🎬 {member.display_name}'s Editor Profile",
        description=f"**{rank}**",
    )

    embed.set_thumbnail(url=member.display_avatar.url)

    embed.add_field(
        name="⭐ Level",
        value=str(level),
        inline=True
    )

    embed.add_field(
        name="✨ XP",
        value=str(xp),
        inline=True
    )

    embed.add_field(
        name="🏆 Battle Wins",
        value=str(wins),
        inline=True
    )

    embed.add_field(
        name="🎯 Challenges",
        value=str(challenges),
        inline=True
    )

    embed.add_field(
        name="⭐ Reputation",
        value=str(reputation),
        inline=True
    )

    embed.add_field(
        name="🎯 Goal",
        value=goals or "No goal set",
        inline=False
    )

    await ctx.send(embed=embed)


# =========================================================
# ADD XP
# =========================================================

@bot.command()
@commands.has_permissions(manage_guild=True)
async def addxp(ctx, member: discord.Member, amount: int):

    if amount <= 0:
        await ctx.send("❌ XP must be greater than 0.")
        return

    add_xp(member.id, amount)

    await ctx.send(
        f"⭐ Added **{amount} XP** to {member.mention}!"
    )


# =========================================================
# LEADERBOARD
# =========================================================

@bot.command()
async def leaderboard(ctx):

    cursor.execute("""
        SELECT user_id, xp, reputation, wins
        FROM users
        ORDER BY xp DESC
        LIMIT 10
    """)

    rows = cursor.fetchall()

    if not rows:
        await ctx.send("No editor data yet!")
        return

    text = ""

    for index, (user_id, xp, reputation, wins) in enumerate(rows, start=1):

        member = ctx.guild.get_member(user_id)

        if member:
            name = member.display_name
        else:
            name = f"User {user_id}"

        level = level_from_xp(xp)

        text += (
            f"**{index}. {name}**\n"
            f"⭐ Level {level} • {xp} XP • 🏆 {wins} wins\n\n"
        )

    embed = discord.Embed(
        title="🏆 ADDICT EDITOR LEADERBOARD",
        description=text
    )

    await ctx.send(embed=embed)


# =========================================================
# REPUTATION
# =========================================================

@bot.command()
async def rep(ctx, member: discord.Member):

    if member == ctx.author:
        await ctx.send("❌ You can't give yourself reputation.")
        return

    create_user(member.id)

    cursor.execute(
        "UPDATE users SET reputation = reputation + 1 WHERE user_id=?",
        (member.id,)
    )

    db.commit()

    await ctx.send(
        f"⭐ {ctx.author.mention} gave reputation to {member.mention}!"
    )


# =========================================================
# DAILY CHALLENGE
# =========================================================

CHALLENGES = [
    ("Velocity Challenge", "Make a clean velocity edit with strong beat sync."),
    ("Cinematic Challenge", "Create a cinematic edit with a powerful opening."),
    ("Color Grade Challenge", "Make a short edit focused heavily on color grading."),
    ("Smoothness Challenge", "Create an edit with extremely smooth transitions."),
    ("Beat Sync Challenge", "Sync every major cut to the music."),
    ("Minimal Challenge", "Make a clean edit using minimal effects."),
    ("VFX Challenge", "Add creative visual effects without overdoing them."),
    ("Story Challenge", "Tell a short story using only clips and music."),
    ("Nostalgia Challenge", "Create a nostalgic edit from an older movie/game."),
    ("30 Second Challenge", "Create your best edit in under 30 seconds.")
]


@bot.command()
async def challenge(ctx):

    title, description = random.choice(CHALLENGES)

    embed = discord.Embed(
        title=f"🎯 DAILY EDITING CHALLENGE",
        description=f"## {title}\n\n{description}"
    )

    embed.add_field(
        name="🔥 Difficulty",
        value="⭐ ⭐ ⭐",
        inline=True
    )

    embed.add_field(
        name="🎬 Category",
        value="Video Editing",
        inline=True
    )

    embed.set_footer(
        text="Submit your edit to the challenge channel!"
    )

    await ctx.send(embed=embed)


# =========================================================
# RANDOM EDIT IDEA
# =========================================================

CHARACTERS = [
    "Spider-Man",
    "Batman",
    "Captain America",
    "Iron Man",
    "Luffy",
    "Gojo",
    "Sukuna",
    "Messi",
    "Cristiano Ronaldo",
    "MrBeast"
]

STYLES = [
    "Cinematic",
    "Velocity",
    "AMV",
    "Phonk",
    "Nostalgic",
    "Dark",
    "Emotional",
    "Hype",
    "Minimal",
    "Storytelling"
]

MUSIC = [
    "Cinematic",
    "Phonk",
    "Orchestral",
    "Emotional",
    "Fast-paced",
    "Nostalgic"
]


@bot.command()
async def idea(ctx):

    character = random.choice(CHARACTERS)
    style = random.choice(STYLES)
    music = random.choice(MUSIC)

    hooks = [
        "Start with a hard beat drop.",
        "Start with a slow close-up.",
        "Start with a surprising quote.",
        "Start with a black screen and sound effect.",
        "Start with the strongest clip."
    ]

    endings = [
        "End on a beat-synced impact.",
        "End with a smooth fade.",
        "End with a freeze frame.",
        "End with a reverse transition.",
        "End with a final cinematic shot."
    ]

    embed = discord.Embed(
        title="💡 RANDOM EDIT IDEA",
        description=f"### {character}"
    )

    embed.add_field(
        name="🎬 Style",
        value=style,
        inline=True
    )

    embed.add_field(
        name="🎵 Music",
        value=music,
        inline=True
    )

    embed.add_field(
        name="🎯 Opening",
        value=random.choice(hooks),
        inline=False
    )

    embed.add_field(
        name="🔥 Ending",
        value=random.choice(endings),
        inline=False
    )

    await ctx.send(embed=embed)


# =========================================================
# GOALS
# =========================================================

@bot.command()
async def goal(ctx, *, text):

    create_user(ctx.author.id)

    cursor.execute(
        "UPDATE users SET goals=? WHERE user_id=?",
        (text, ctx.author.id)
    )

    db.commit()

    await ctx.send(
        f"🎯 **Goal saved!**\n\n{ctx.author.mention}\n> {text}"
    )


# =========================================================
# PRESET LIBRARY
# =========================================================

@bot.command()
async def addpreset(ctx, category, name, link):

    cursor.execute(
        """
        INSERT INTO presets (name, category, link, added_by)
        VALUES (?, ?, ?, ?)
        """,
        (name, category, link, ctx.author.id)
    )

    db.commit()

    await ctx.send(
        f"📦 Added preset **{name}** to `{category}`!"
    )


@bot.command()
async def preset(ctx, *, category):

    cursor.execute(
        """
        SELECT name, link
        FROM presets
        WHERE LOWER(category)=LOWER(?)
        LIMIT 10
        """,
        (category,)
    )

    rows = cursor.fetchall()

    if not rows:
        await ctx.send(
            f"📦 No presets found for **{category}**."
        )
        return

    text = ""

    for name, link in rows:
        text += f"📦 **{name}**\n{link}\n\n"

    embed = discord.Embed(
        title=f"📦 PRESETS — {category}",
        description=text
    )

    await ctx.send(embed=embed)


# =========================================================
# HIRE AN EDITOR
# =========================================================

@bot.command()
async def hire(ctx, *, description):

    embed = discord.Embed(
        title="🔎 EDITOR NEEDED",
        description=description
    )

    embed.add_field(
        name="👤 Posted by",
        value=ctx.author.mention
    )

    embed.set_footer(
        text="Editors can contact the requester."
    )

    await ctx.send(embed=embed)


# =========================================================
# SERVER STATS
# =========================================================

@bot.command()
async def stats(ctx):

    guild = ctx.guild

    text_channels = len(guild.text_channels)
    voice_channels = len(guild.voice_channels)
    roles = len(guild.roles)

    embed = discord.Embed(
        title=f"📊 {guild.name} SERVER STATS"
    )

    embed.add_field(
        name="👥 Members",
        value=guild.member_count,
        inline=True
    )

    embed.add_field(
        name="💬 Text Channels",
        value=text_channels,
        inline=True
    )

    embed.add_field(
        name="🔊 Voice Channels",
        value=voice_channels,
        inline=True
    )

    embed.add_field(
        name="🎭 Roles",
        value=roles,
        inline=True
    )

    await ctx.send(embed=embed)


# =========================================================
# EDIT BATTLE
# =========================================================

@bot.command()
async def editbattle(ctx, *, description):

    cursor.execute(
        """
        INSERT INTO battles
        (channel_id, creator_id, description)
        VALUES (?, ?, ?)
        """,
        (ctx.channel.id, ctx.author.id, description)
    )

    db.commit()

    embed = discord.Embed(
        title="🎬 EDIT BATTLE",
        description=description
    )

    embed.add_field(
        name="📤 Submission",
        value="Post your edit in this channel.",
        inline=False
    )

    embed.add_field(
        name="🗳️ Voting",
        value="React with 🏆 to vote.",
        inline=False
    )

    message = await ctx.send(embed=embed)

    await message.add_reaction("🏆")


# =========================================================
# RESET NICKNAMES
# =========================================================

@bot.command()
@commands.has_permissions(manage_nicknames=True)
async def resetnicks(ctx):

    changed = 0
    failed = 0

    status = await ctx.send(
        "🔄 **Resetting nicknames...**"
    )

    for member in ctx.guild.members:

        try:

            if member.nick is not None:

                await member.edit(nick=None)
                changed += 1

        except:

            failed += 1

    await status.edit(
        content=(
            f"✅ **Nickname reset complete!**\n\n"
            f"Changed: **{changed}**\n"
            f"Failed: **{failed}**"
        )
    )


# =========================================================
# ERROR HANDLER
# =========================================================

@bot.event
async def on_command_error(ctx, error):

    if isinstance(error, commands.MissingPermissions):

        await ctx.send(
            "❌ You don't have permission to use this command."
        )

    elif isinstance(error, commands.MissingRequiredArgument):

        await ctx.send(
            "❌ You're missing something from the command."
        )

    elif isinstance(error, commands.MemberNotFound):

        await ctx.send(
            "❌ I couldn't find that member."
        )

    elif isinstance(error, commands.CommandNotFound):

        return

    else:

        print(f"Command error: {error}")


# =========================================================
# START BOT
# =========================================================

bot.run(os.environ["BOT_TOKEN"])

bot.run(os.environ["BOT_TOKEN"])
