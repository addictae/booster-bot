import discord
from discord.ext import commands, tasks
import os
from dotenv import load_dotenv
import json
from datetime import datetime, timedelta, timezone

load_dotenv()

# ============================================================
# CONFIGURATION
# ============================================================

GUILD_ID = 1473513338854965378
MOD_ROLE_ID = 1473527407003828419
BOOST_PERIOD_DAYS = 30
DATA_FILE = "booster_data.json"
PACK_CHANNEL_ID = 1556280346931236895

# ============================================================
# YOUR EDITING PACKS
# ============================================================

PACKS = {
    "Caf like texts": "https://www.mediafire.com/file/btebtprxab0zkhh/CAF_like_Texts_by_AddictAE.aep/file",
    "Brian Moser Fall from sky edit pjf": "https://www.mediafire.com/file/pxdi4xif6x9upfd/fall+from+sky+moser+EDIT+by+AddictAE.zip/file",
    "hawkeye montagem unknown edit": "https://www.mediafire.com/file/0hod5bck5ghackp/Montagem+Unknown+edit+part+addictae+pjf.zip/file",
    "CGZ OR 24KJhon like text": "https://www.mediafire.com/file/26rsla82yr49s5r/AddictAE+Professional+Text+Pack.zip/file",
    "Click popup expensive ui": "https://www.mediafire.com/file/pm4n9xkwhgoo1f1/Click+EXPENSIVE+UI.zip/file",
    "Specter Texts 1": "https://www.mediafire.com/file/e595mxvbugvy12k/specter+like+texts+pt+1.aep/file",
    "Specter Texts 2": "https://www.mediafire.com/file/5kpkxn9pzuji5vs/specter+like+texts+pt+2.aep/file",
    "Specter Texts 3": "https://www.mediafire.com/file/zy8ypa7way7rch9/specter+like+texts+pt+3.aep/file",
    "Specter Texts 4": "https://www.mediafire.com/file/etkev3wdnu48non/text+4.aep/file",
    "Specter Watermark": "https://www.mediafire.com/file/i7f5vz8wwv205s3/Specter+Watermark.aep/file",
    "Brinkz Texts 1": "https://www.mediafire.com/file/wqkld7ag2col2d4/Brinkz+Texts+pt.1.aep/file",
}

# ============================================================
# BOT SETUP
# ============================================================

intents = discord.Intents.default()
intents.members = True
# Prefix commands are not currently used, but this removes the
# Message Content Intent warning if you later add message commands.
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ============================================================
# DATABASE
# ============================================================

def load_data():
    default = {"users": {}, "mod_log_channel": None}
    if not os.path.exists(DATA_FILE):
        return default
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            loaded = json.load(file)
        if not isinstance(loaded, dict):
            return default
        loaded.setdefault("users", {})
        loaded.setdefault("mod_log_channel", None)
        return loaded
    except (json.JSONDecodeError, OSError):
        # Do not overwrite a damaged file automatically.
        print("WARNING: Could not read booster_data.json. Starting with empty in-memory data.")
        return default


def save_data():
    temp_file = DATA_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)
    os.replace(temp_file, DATA_FILE)


data = load_data()


def get_user_data(user_id):
    user_id = str(user_id)
    if user_id not in data["users"]:
        data["users"][user_id] = {}
    user = data["users"][user_id]
    user.setdefault("boost_start", None)
    user.setdefault("claimed_periods", [])
    user.setdefault("last_dm_period", 0)
    user.setdefault("test_boost", False)
    user.setdefault("boost_count", 1)
    user.setdefault("orders", {})
    user.setdefault("test_original", None)
    return user


# ============================================================
# TIME AND MEMBER HELPERS
# ============================================================

def current_time():
    return datetime.now(timezone.utc)


def to_iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def from_iso(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def get_guild_member(user_id):
    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        return None
    member = guild.get_member(int(user_id))
    if member is not None:
        return member
    try:
        return await guild.fetch_member(int(user_id))
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
        return None


def is_boosting(member):
    if member is None:
        return False
    user = get_user_data(member.id)
    return bool(user.get("test_boost")) or member.premium_since is not None


def get_boost_start(member):
    user = get_user_data(member.id)
    if user.get("test_boost") and user.get("boost_start"):
        return from_iso(user["boost_start"])
    if member and member.premium_since:
        # Use the saved start if available; otherwise Discord's timestamp.
        if not user.get("boost_start"):
            user["boost_start"] = to_iso(member.premium_since)
            save_data()
        return from_iso(user["boost_start"])
    return None


def get_earned_periods(member):
    if member is None or not is_boosting(member):
        return 0
    start = get_boost_start(member)
    if start is None:
        return 0
    elapsed_days = max(0, (current_time() - start).days)
    return elapsed_days // BOOST_PERIOD_DAYS


def order_key(period, slot):
    return f"{period}:{slot}"


def get_order(user, period, slot):
    return user.setdefault("orders", {}).get(order_key(period, slot))


def get_order_delivery_deadline(order):
    """Return this order's deadline, migrating older confirmed orders safely."""
    deadline = order.get("delivery_deadline")
    if deadline:
        return from_iso(deadline)

    # Older versions stored the confirmation time in updated_at.
    confirmed_at = order.get("confirmed_at") or order.get("updated_at")
    if not confirmed_at:
        return None

    confirmed_time = from_iso(confirmed_at)
    deadline = confirmed_time + timedelta(days=BOOST_PERIOD_DAYS)
    order["confirmed_at"] = to_iso(confirmed_time)
    order["delivery_deadline"] = to_iso(deadline)
    save_data()
    return deadline


def get_or_create_order(user, period, slot):
    key = order_key(period, slot)
    orders = user.setdefault("orders", {})
    if key not in orders:
        orders[key] = {
            "status": "awaiting_selection",
            "pack": None,
            "created_at": to_iso(current_time()),
            "updated_at": to_iso(current_time()),
            "test": bool(user.get("test_boost")),
        }
    return orders[key]


def get_next_order_slot(member):
    user = get_user_data(member.id)
    earned = get_earned_periods(member)
    boost_count = max(1, min(14, int(user.get("boost_count", 1))))
    orders = user.setdefault("orders", {})
    for period in range(1, earned + 2):
        # Period 1 can be ordered as soon as boost starts.
        # Period N+1 can be pre-ordered after period N has been delivered.
        for slot in range(1, boost_count + 1):
            key = order_key(period, slot)
            order = orders.get(key)
            if order is None:
                if period == 1 or orders.get(order_key(period - 1, slot), {}).get("status") == "delivered":
                    return period, slot
            elif order.get("status") in ("awaiting_selection", "pending"):
                return period, slot
    return None


# ============================================================
# MODERATOR AND LOG HELPERS
# ============================================================

def is_mod(member):
    if member is None:
        return False
    if member.guild_permissions.administrator:
        return True
    return any(role.id == MOD_ROLE_ID for role in getattr(member, "roles", []))


async def send_mod_log(guild, title, description, emoji="📋"):
    if guild is None:
        return
    channel_id = data.get("mod_log_channel")
    if not channel_id:
        return
    channel = guild.get_channel(int(channel_id))
    if channel is None:
        return
    embed = discord.Embed(
        title=f"{emoji} {title}",
        description=description,
        timestamp=current_time(),
        color=discord.Color.blurple(),
    )
    embed.set_footer(text="CHIMPU EDITCORD • Booster System")
    try:
        await channel.send(embed=embed)
    except Exception as error:
        print(f"Mod log error: {error}")


async def log_member_action(member, title, details, emoji="📋"):
    await send_mod_log(member.guild if member else bot.get_guild(GUILD_ID), title, details, emoji)


# ============================================================
# ORDER MENUS AND INTERACTIONS
# ============================================================

def pack_options():
    return [discord.SelectOption(label=name, value=name) for name in PACKS]


class PackOrderSelect(discord.ui.Select):
    def __init__(self, user_id, period, slot):
        self.user_id = int(user_id)
        self.period = int(period)
        self.slot = int(slot)
        super().__init__(
            placeholder="Choose the editing pack you want to order...",
            min_values=1,
            max_values=1,
            options=pack_options(),
            custom_id=f"order_select:{self.user_id}:{self.period}:{self.slot}",
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("❌ This order menu isn't for you.", ephemeral=True)
            return
        member = await get_guild_member(self.user_id)
        if member is None or not is_boosting(member):
            await interaction.response.send_message("❌ You must still be boosting to manage this order.", ephemeral=True)
            return
        user = get_user_data(self.user_id)
        order = get_or_create_order(user, self.period, self.slot)
        if order.get("status") == "delivered":
            await interaction.response.send_message("This pack has already been delivered.", ephemeral=True)
            return

        selected_pack = self.values[0]
        order["pack"] = selected_pack
        order["status"] = "confirming"
        order["updated_at"] = to_iso(current_time())
        save_data()

        view = OrderConfirmView(self.user_id, self.period, self.slot)
        embed = discord.Embed(
            title="📦 Confirm your pack order",
            description=(
                f"You selected **{selected_pack}**.\n\n"
                f"**Delivery:** After {BOOST_PERIOD_DAYS} days of continuous boosting.\n\n"
                "Your order is only placed after you press **Yes, place order**."
            ),
            color=discord.Color.gold(),
        )
        await interaction.response.edit_message(embed=embed, view=view)
        await log_member_action(
            member, "Pack Selected",
            f"**Member:** {member.mention}\n**Pack:** `{selected_pack}`\n"
            f"**Reward period:** `{self.period}` • **Slot:** `{self.slot}`",
            "🛒",
        )


class PackOrderView(discord.ui.View):
    def __init__(self, user_id, period, slot):
        super().__init__(timeout=None)
        self.add_item(PackOrderSelect(user_id, period, slot))


class OrderConfirmView(discord.ui.View):
    def __init__(self, user_id, period, slot):
        super().__init__(timeout=None)
        self.user_id = int(user_id)
        self.period = int(period)
        self.slot = int(slot)

        yes = discord.ui.Button(
            label="Yes, place order", style=discord.ButtonStyle.success, emoji="✅",
            custom_id=f"order_yes:{self.user_id}:{self.period}:{self.slot}"
        )
        no = discord.ui.Button(
            label="No, cancel", style=discord.ButtonStyle.danger, emoji="✖️",
            custom_id=f"order_no:{self.user_id}:{self.period}:{self.slot}"
        )
        yes.callback = self.confirm
        no.callback = self.cancel
        self.add_item(yes)
        self.add_item(no)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("❌ This order isn't yours.", ephemeral=True)
            return False
        return True

    async def confirm(self, interaction: discord.Interaction):
        if not await self.interaction_check(interaction):
            return
        member = await get_guild_member(self.user_id)
        if member is None or not is_boosting(member):
            await interaction.response.edit_message(
                content="❌ Your boost is no longer active, so this order cannot be placed.",
                embed=None, view=None
            )
            return
        user = get_user_data(self.user_id)
        order = get_order(user, self.period, self.slot)
        if not order or not order.get("pack"):
            await interaction.response.send_message("Please select a pack first.", ephemeral=True)
            return
        if order.get("status") == "delivered":
            await interaction.response.send_message("This order has already been delivered.", ephemeral=True)
            return

        confirmed_at = current_time()
        order["status"] = "pending"
        order["confirmed_at"] = to_iso(confirmed_at)
        order["delivery_deadline"] = to_iso(
            confirmed_at + timedelta(days=BOOST_PERIOD_DAYS)
        )
        order.pop("test_delivery_simulated_at", None)
        order["updated_at"] = to_iso(confirmed_at)
        save_data()

        pack_name = order["pack"]
        try:
            await interaction.response.defer()
            await interaction.message.delete()
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass

        embed = discord.Embed(
            title="✅ Your order has been placed!",
            description=(
                f"**Ordered pack:** {pack_name}\n\n"
                f"📦 Your pack will arrive by DM after **{BOOST_PERIOD_DAYS} days of continuous boosting**.\n\n"
                "Don't worry — a month will pass before you know it! Think of it like an Amazon delivery: "
                "your order is saved, and we'll deliver it once your boost period is complete. ❤️\n\n"
                "Changed your mind? You can change your pack anytime before delivery."
            ),
            color=discord.Color.green(),
        )
        await member.send(embed=embed, view=OrderPlacedView(self.user_id, self.period, self.slot))
        await log_member_action(
            member, "Order Confirmed",
            f"**Member:** {member.mention}\n**Pack:** `{pack_name}`\n"
            f"**Period:** `{self.period}` • **Slot:** `{self.slot}`",
            "✅",
        )

    async def cancel(self, interaction: discord.Interaction):
        if not await self.interaction_check(interaction):
            return
        member = await get_guild_member(self.user_id)
        user = get_user_data(self.user_id)
        order = get_order(user, self.period, self.slot)
        if order and order.get("status") != "delivered":
            order["status"] = "cancelled"
            order["updated_at"] = to_iso(current_time())
            save_data()
        try:
            await interaction.response.defer()
            await interaction.message.delete()
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass
        if member:
            await member.send("❌ **Order cancelled.** No pack has been ordered.")
        await log_member_action(
            member, "Order Cancelled",
            f"**Member:** {member.mention if member else self.user_id}\n"
            f"**Pack:** `{order.get('pack') if order else 'Not selected'}`\n"
            f"**Period:** `{self.period}` • **Slot:** `{self.slot}`",
            "❌",
        )


class ChangePackView(discord.ui.View):
    def __init__(self, user_id, period, slot):
        super().__init__(timeout=None)
        self.user_id = int(user_id)
        self.period = int(period)
        self.slot = int(slot)
        button = discord.ui.Button(
            label="Change my pack", style=discord.ButtonStyle.primary, emoji="🔄",
            custom_id=f"order_change:{self.user_id}:{self.period}:{self.slot}"
        )
        button.callback = self.change
        self.add_item(button)

    async def change(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("❌ This order isn't yours.", ephemeral=True)
            return
        member = await get_guild_member(self.user_id)
        if member is None or not is_boosting(member):
            await interaction.response.send_message("❌ You must still be boosting to change this order.", ephemeral=True)
            return
        user = get_user_data(self.user_id)
        order = get_order(user, self.period, self.slot)
        if not order or order.get("status") != "pending":
            await interaction.response.send_message("This order can no longer be changed.", ephemeral=True)
            return
        previous_pack = order.get("pack")
        order["status"] = "awaiting_selection"
        order["updated_at"] = to_iso(current_time())
        save_data()
        embed = discord.Embed(
            title="🔄 Change your ordered pack",
            description=(
                f"Your current pack is **{previous_pack or 'Unknown'}**.\n"
                "Choose a different pack below. You'll be asked to confirm the change."
            ),
            color=discord.Color.blurple(),
        )
        await interaction.response.edit_message(embed=embed, view=ChangePackSelectView(self.user_id, self.period, self.slot))
        await log_member_action(
            member, "Pack Change Requested",
            f"**Member:** {member.mention}\n**Previous pack:** `{previous_pack}`\n"
            f"**Period:** `{self.period}` • **Slot:** `{self.slot}`",
            "🔄",
        )


class ChangePackSelectView(discord.ui.View):
    def __init__(self, user_id, period, slot):
        super().__init__(timeout=None)
        self.add_item(PackOrderSelect(user_id, period, slot))


class DeliveryView(discord.ui.View):
    def __init__(self, user_id, period, slot):
        super().__init__(timeout=None)
        self.user_id = int(user_id)
        self.period = int(period)
        self.slot = int(slot)
        button = discord.ui.Button(
            label="Order another exclusive pack", style=discord.ButtonStyle.primary, emoji="💎",
            custom_id=f"order_next:{self.user_id}:{self.period}:{self.slot}"
        )
        button.callback = self.next_order
        self.add_item(button)

    async def next_order(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("❌ This delivery isn't yours.", ephemeral=True)
            return
        member = await get_guild_member(self.user_id)
        if member is None or not is_boosting(member):
            await interaction.response.send_message("You need an active boost to place another order.", ephemeral=True)
            return
        user = get_user_data(self.user_id)
        next_period = self.period + 1
        next_slot = self.slot
        existing = get_order(user, next_period, next_slot)
        if existing and existing.get("status") in ("pending", "confirming", "delivered"):
            await interaction.response.send_message("Your next pack order already exists.", ephemeral=True)
            return
        get_or_create_order(user, next_period, next_slot)
        save_data()
        await interaction.response.send_message(
            "Choose your next month's exclusive editing pack:",
            view=PackOrderView(self.user_id, next_period, next_slot),
            ephemeral=True,
        )
        await log_member_action(
            member, "Next Month Order Menu Opened",
            f"**Member:** {member.mention}\n**Period:** `{next_period}` • **Slot:** `{next_slot}`",
            "💎",
        )


# ============================================================
# ORDER PROMPT AND DELIVERY
# ============================================================

async def send_order_menu(member, period, slot):
    if member is None:
        return False
    user = get_user_data(member.id)
    order = get_or_create_order(user, period, slot)
    if order.get("status") in ("pending", "confirming", "delivered"):
        return False
    order["status"] = "awaiting_selection"
    order["updated_at"] = to_iso(current_time())
    save_data()

    embed = discord.Embed(
        title="💎 Choose your exclusive booster pack",
        description=(
            f"Thank you for supporting **CHIMPU EDITCORD**! ❤️\n\n"
            f"Choose the editing pack you'd like to order for reward period **{period}**.\n"
            f"Your pack will be delivered by DM after **{BOOST_PERIOD_DAYS} days of continuous boosting**.\n\n"
            "Select a pack below to continue."
        ),
        color=discord.Color.blurple(),
    )
    try:
        await member.send(embed=embed, view=PackOrderView(member.id, period, slot))
        await send_mod_log(
            member.guild, "Pack Order Menu Sent",
            f"**Member:** {member.mention}\n**Period:** `{period}` • **Slot:** `{slot}`",
            "📨",
        )
        return True
    except discord.Forbidden:
        await send_mod_log(
            member.guild, "Order DM Failed",
            f"**Member:** {member.mention}\n**Period:** `{period}` • **Slot:** `{slot}`\n"
            "**Reason:** Member DMs are closed.",
            "⚠️",
        )
        print(f"Could not DM {member}: DMs are closed.")
        return False
    except Exception as error:
        print(f"Order menu DM error for {member}: {error}")
        return False


async def deliver_order(member, period, slot, force=False):
    if member is None:
        return False
    user = get_user_data(member.id)
    order = get_order(user, period, slot)
    # Every delivery, including moderator bypass, requires a confirmed order.
    if not order or order.get("status") != "pending" or not order.get("pack"):
        return False
    # Manual moderator delivery skips the order's 30-day wait, but still
    # requires the member to be actively boosting.
    if not is_boosting(member):
        return False
    if not force:
        deadline = get_order_delivery_deadline(order)
        if deadline is None or current_time() < deadline:
            return False

    pack_name = order["pack"]
    pack_url = PACKS.get(pack_name)
    if not pack_url:
        print(f"Unknown pack saved for {member}: {pack_name}")
        return False

    embed = discord.Embed(
        title="🎁 Your ordered pack has arrived!",
        description=(
            "Thank you for being patient and continuously supporting **CHIMPU EDITCORD**! ❤️\n\n"
            f"Your ordered pack **{pack_name}** is ready:\n{pack_url}\n\n"
            "Enjoy your pack! Keep boosting and order more exclusive editing packs next month. 💎"
        ),
        color=discord.Color.green(),
    )
    try:
        await member.send(embed=embed, view=DeliveryView(member.id, period, slot))
        order["status"] = "delivered"
        order["delivered_at"] = to_iso(current_time())
        order["updated_at"] = to_iso(current_time())
        user.setdefault("claimed_periods", [])
        key = order_key(period, slot)
        if key not in user["claimed_periods"]:
            user["claimed_periods"].append(key)
        save_data()
        await log_member_action(
            member, "Pack Delivered",
            f"**Member:** {member.mention}\n**Pack:** `{pack_name}`\n"
            f"**Period:** `{period}` • **Slot:** `{slot}`",
            "🎁",
        )
        return True
    except discord.Forbidden:
        await log_member_action(
            member, "Pack Delivery DM Failed",
            f"**Member:** {member.mention}\n**Pack:** `{pack_name}`\n"
            f"**Period:** `{period}` • **Slot:** `{slot}`\n"
            "**Reason:** Member DMs are closed. Delivery remains pending and will retry.",
            "⚠️",
        )
        return False
    except Exception as error:
        print(f"Delivery DM error for {member}: {error}")
        return False


# ============================================================
# AUTOMATIC BOOSTER CHECKER
# ============================================================

@tasks.loop(minutes=10)
async def booster_checker():
    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        return
    try:
        await guild.chunk()
    except Exception as error:
        print(f"Member chunk error: {error}")

    for member in guild.members:
        if member.bot or not is_boosting(member):
            continue
        user = get_user_data(member.id)
        earned = get_earned_periods(member)
        boost_count = max(1, min(14, int(user.get("boost_count", 1))))

        # Each confirmed order is delivered only after its own 30-day deadline.
        for key, order in list(user.setdefault("orders", {}).items()):
            if order.get("status") != "pending":
                continue
            try:
                period_str, slot_str = key.split(":", 1)
                period, slot = int(period_str), int(slot_str)
            except (ValueError, TypeError):
                continue
            if slot <= boost_count:
                await deliver_order(member, period, slot)

        # Create/send the first order menu when boost starts, and later menus
        # after the previous month's corresponding pack has been delivered.
        for period in range(1, earned + 2):
            for slot in range(1, boost_count + 1):
                key = order_key(period, slot)
                order = user.setdefault("orders", {}).get(key)
                if order is None:
                    if period == 1 or user["orders"].get(order_key(period - 1, slot), {}).get("status") == "delivered":
                        await send_order_menu(member, period, slot)
                        break
                elif order.get("status") == "awaiting_selection":
                    # Do not spam DMs; menu is sent once and persistent view is restored on restart.
                    continue
            else:
                continue
            break


# ============================================================
# BOT READY AND PERSISTENT VIEW RESTORE
# ============================================================

def restore_order_view(user_id, period, slot, status):
    if status == "awaiting_selection":
        bot.add_view(PackOrderView(user_id, period, slot))
    elif status == "confirming":
        bot.add_view(OrderConfirmView(user_id, period, slot))
    elif status == "pending":
        bot.add_view(OrderPlacedView(user_id, period, slot))


class OrderPlacedView(ChangePackView):
    pass


@bot.event
async def on_ready():
    print("----------------------------------------")
    print(f"Logged in as: {bot.user}")
    print(f"Bot ID: {bot.user.id}")
    print("----------------------------------------")

    try:
        guild_obj = discord.Object(id=GUILD_ID)
        bot.tree.copy_global_to(guild=guild_obj)
        await bot.tree.sync(guild=guild_obj)
        print("Slash commands synced.")
    except Exception as error:
        print(f"Command sync error: {error}")

    for user_id, user in data["users"].items():
        try:
            for key, order in user.get("orders", {}).items():
                if order.get("status") not in ("awaiting_selection", "confirming", "pending"):
                    continue
                period_str, slot_str = key.split(":", 1)
                restore_order_view(int(user_id), int(period_str), int(slot_str), order["status"])
        except Exception as error:
            print(f"View restore error for {user_id}: {error}")

    if not booster_checker.is_running():
        booster_checker.start()
        print("Booster checker started.")


# ============================================================
# BOOST DETECTION
# ============================================================

@bot.event
async def on_member_update(before, after):
    if before.premium_since is None and after.premium_since is not None:
        print(f"{after} started boosting!")
        user = get_user_data(after.id)
        user["test_boost"] = False
        user["boost_start"] = to_iso(after.premium_since)
        user["orders"] = {}
        user["claimed_periods"] = []
        save_data()

        try:
            await after.send(
                "💎 **Thank you for boosting CHIMPU EDITCORD!**\n\n"
                "We really appreciate your support! ❤️\n\n"
                "You can choose and place your editing-pack order now. "
                f"Your pack will be delivered after **{BOOST_PERIOD_DAYS} days of continuous boosting**.\n\n"
                "Don't worry, one month will pass easily — think of it like an Amazon delivery! 📦"
            )
        except discord.Forbidden:
            print(f"Couldn't send boost welcome DM to {after}")

        await send_mod_log(
            after.guild, "New Server Booster",
            f"**User:** {after.mention}\n**User ID:** `{after.id}`\n"
            f"**Boost Started:** <t:{int(after.premium_since.timestamp())}:F>",
            "🚀",
        )
        # Send first order menu immediately.
        await send_order_menu(after, 1, 1)

    elif before.premium_since is not None and after.premium_since is None:
        print(f"{after} stopped boosting.")
        user = get_user_data(after.id)
        user["test_boost"] = False
        user["boost_start"] = None
        user["orders"] = {}
        user["claimed_periods"] = []
        save_data()
        await send_mod_log(
            after.guild, "Booster Stopped",
            f"**User:** {after.mention}\n**User ID:** `{after.id}`\n"
            "Pending orders and unearned rewards were reset because continuous boosting ended.",
            "🔴",
        )


# ============================================================
# USER COMMAND
# ============================================================

@bot.tree.command(name="boosterpack", description="Check or open your booster pack order.")
async def boosterpack(interaction: discord.Interaction):
    member = await get_guild_member(interaction.user.id)
    if member is None:
        await interaction.response.send_message("❌ I couldn't find you as a member of the server.", ephemeral=True)
        return
    if not is_boosting(member):
        await interaction.response.send_message("❌ You need to be boosting the server.", ephemeral=True)
        return

    user = get_user_data(member.id)
    # Re-open an existing active order if one exists.
    for key, order in user.setdefault("orders", {}).items():
        if order.get("status") in ("awaiting_selection", "pending"):
            period_str, slot_str = key.split(":", 1)
            period, slot = int(period_str), int(slot_str)
            if order["status"] == "pending":
                await interaction.response.send_message(
                    f"Your current order is **{order.get('pack')}**. You can change it in your DMs.",
                    ephemeral=True,
                )
            else:
                await interaction.response.send_message(
                    "Choose your editing pack:",
                    view=PackOrderView(member.id, period, slot),
                    ephemeral=True,
                )
            return

    next_slot = get_next_order_slot(member)
    if next_slot is None:
        await interaction.response.send_message("You don't have a new pack order available right now.", ephemeral=True)
        return
    period, slot = next_slot
    await interaction.response.send_message(
        "Choose your editing pack:",
        view=PackOrderView(member.id, period, slot),
        ephemeral=True,
    )


# ============================================================
# MOD LOG SETUP
# ============================================================

@bot.tree.command(name="setup-modlog", description="MOD ONLY - Create the private booster mod-log channel.")
async def setup_modlog(interaction: discord.Interaction):
    member = await get_guild_member(interaction.user.id)
    if not is_mod(member):
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return
    guild = interaction.guild
    if guild is None:
        await interaction.response.send_message("❌ Use this command inside the server.", ephemeral=True)
        return

    existing_id = data.get("mod_log_channel")
    if existing_id:
        existing = guild.get_channel(int(existing_id))
        if existing:
            await interaction.response.send_message(f"✅ Mod log is already set up: {existing.mention}", ephemeral=True)
            return

    mod_role = guild.get_role(MOD_ROLE_ID)
    if mod_role is None:
        await interaction.response.send_message("❌ I couldn't find the configured Moderator role.", ephemeral=True)
        return

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        guild.me: discord.PermissionOverwrite(
            view_channel=True, send_messages=True, embed_links=True, read_message_history=True
        ),
        mod_role: discord.PermissionOverwrite(
            view_channel=True, send_messages=False, read_message_history=True
        ),
    }
    try:
        channel = await guild.create_text_channel(
            "mod-logs", overwrites=overwrites, reason="Booster system mod log"
        )
    except Exception as error:
        await interaction.response.send_message(f"❌ Couldn't create the channel: `{error}`", ephemeral=True)
        return

    data["mod_log_channel"] = channel.id
    save_data()
    await interaction.response.send_message(f"✅ Mod log successfully created: {channel.mention}", ephemeral=True)
    await send_mod_log(guild, "Mod Log Enabled", f"**Set up by:** {interaction.user.mention}", "🛠️")


# ============================================================
# MODERATOR TEST COMMANDS
# ============================================================

@bot.tree.command(name="booster-test", description="MOD ONLY - Start a temporary fake boost and test the order flow.")
async def booster_test(interaction: discord.Interaction):
    member = await get_guild_member(interaction.user.id)
    if not is_mod(member):
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return

    user = get_user_data(member.id)
    if user.get("test_boost"):
        await interaction.response.send_message("A test boost is already active. Use `/booster-reset` first.", ephemeral=True)
        return

    # Keep real data safe and restore it when the test is reset.
    user["test_original"] = {
        "boost_start": user.get("boost_start"),
        "orders": user.get("orders", {}),
        "claimed_periods": user.get("claimed_periods", []),
    }
    user["test_boost"] = True
    user["boost_start"] = to_iso(current_time())
    user["orders"] = {}
    user["claimed_periods"] = []
    save_data()

    await interaction.response.send_message(
        "🧪 **Temporary test boost started.** Your fake boost is active, and the order menu is in your DMs.\n"
        "Use `/booster-test-deliver` to simulate the 30-day wait and test delivery. "
        "Use `/booster-reset` to restore your previous data.",
        ephemeral=True,
    )
    await send_order_menu(member, 1, 1)
    await send_mod_log(
        interaction.guild, "Temporary Test Boost Started",
        f"**Moderator:** {member.mention}\n**Test:** Fake boost; real boost status is unchanged.",
        "🧪",
    )


@bot.tree.command(name="booster-test-deliver", description="MOD ONLY - Simulate 30 days and deliver your test order.")
async def booster_test_deliver(interaction: discord.Interaction):
    member = await get_guild_member(interaction.user.id)
    if not is_mod(member):
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return
    user = get_user_data(member.id)
    if not user.get("test_boost"):
        await interaction.response.send_message("Start a test first with `/booster-test`.", ephemeral=True)
        return

    order = get_order(user, 1, 1)
    if not order or order.get("status") != "pending":
        await interaction.response.send_message(
            "First select a pack and press **Yes, place order** in your test DM.",
            ephemeral=True,
        )
        return

    # Simulate the order's waiting period by advancing only this test order's
    # delivery deadline. Never alter boost_start or any real boost timestamp.
    if not order.get("test"):
        await interaction.response.send_message(
            "This order isn't a test order. Start a fresh `/booster-test` first.",
            ephemeral=True,
        )
        return
    if not order.get("confirmed_at"):
        await interaction.response.send_message(
            "This test order has no confirmation timestamp. Place the order again.",
            ephemeral=True,
        )
        return
    order["delivery_deadline"] = to_iso(current_time())
    order["test_delivery_simulated_at"] = to_iso(current_time())
    save_data()
    await interaction.response.send_message("🧪 Simulating 30 continuous days and delivering your test order...", ephemeral=True)
    delivered = await deliver_order(member, 1, 1)
    if delivered:
        await send_mod_log(
            interaction.guild, "Test Delivery Completed",
            f"**Moderator:** {member.mention}\n**Pack:** `{order.get('pack')}`",
            "🧪",
        )


@bot.tree.command(name="booster-reset", description="MOD ONLY - End test mode and restore your previous booster data.")
async def booster_reset(interaction: discord.Interaction):
    member = await get_guild_member(interaction.user.id)
    if not is_mod(member):
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return
    user = get_user_data(member.id)
    if not user.get("test_boost"):
        await interaction.response.send_message("No temporary test boost is active.", ephemeral=True)
        return

    original = user.get("test_original") or {}
    user["boost_start"] = original.get("boost_start")
    user["orders"] = original.get("orders", {})
    user["claimed_periods"] = original.get("claimed_periods", [])
    user["test_boost"] = False
    user["test_original"] = None
    save_data()
    await interaction.response.send_message("♻️ **Test mode ended.** Your previous booster data has been restored.", ephemeral=True)
    await send_mod_log(
        interaction.guild, "Temporary Test Boost Reset",
        f"**Moderator:** {member.mention}\nPrevious real booster data restored.",
        "♻️",
    )


@bot.tree.command(name="booster-status", description="MOD ONLY - Check your booster reward and order status.")
async def booster_status(interaction: discord.Interaction):
    member = await get_guild_member(interaction.user.id)
    if not is_mod(member):
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return
    user = get_user_data(member.id)
    earned = get_earned_periods(member)
    lines = [
        f"Boosting: `{is_boosting(member)}`",
        f"Test mode: `{user.get('test_boost', False)}`",
        f"Boost count: `{user.get('boost_count', 1)}`",
        f"Completed 30-day periods: `{earned}`",
        f"Orders: `{len(user.get('orders', {}))}`",
    ]
    for key, order in user.get("orders", {}).items():
        lines.append(f"• `{key}` — `{order.get('status')}` — `{order.get('pack') or 'No pack selected'}`")
    await interaction.response.send_message("🧪 **Booster Status**\n\n" + "\n".join(lines), ephemeral=True)


@bot.tree.command(name="setboosts", description="MOD ONLY - Set how many monthly pack orders a member receives.")
@discord.app_commands.describe(member="The booster", amount="Number of packs per 30-day period (1-14)")
async def setboosts(
    interaction: discord.Interaction,
    member: discord.Member,
    amount: discord.app_commands.Range[int, 1, 14],
):
    moderator = interaction.user if isinstance(interaction.user, discord.Member) else None
    if not is_mod(moderator):
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return
    target = get_user_data(member.id)
    target["boost_count"] = int(amount)
    save_data()
    await interaction.response.send_message(
        f"✅ Set {member.mention}'s monthly pack count to **{amount}**.",
        ephemeral=True,
    )
    await send_mod_log(
        interaction.guild, "Monthly Pack Count Updated",
        f"**Member:** {member.mention}\n**Set by:** {interaction.user.mention}\n**Pack count:** `{amount}`",
        "💎",
    )



# ============================================================
# MODERATOR BOOST PROFILES AND MANUAL DELIVERY
# ============================================================

def format_order_status(status):
    labels = {
        "awaiting_selection": "Waiting for pack selection",
        "confirming": "Waiting for member confirmation",
        "pending": "Ordered • waiting for delivery date",
        "delivered": "Delivered",
        "cancelled": "Cancelled",
    }
    return labels.get(status, str(status).replace("_", " ").title())


def build_boost_profile_embed(member):
    user = get_user_data(member.id)
    active = is_boosting(member)
    start = get_boost_start(member) if active else None
    earned = get_earned_periods(member) if active else 0

    embed = discord.Embed(
        title=f"{'<a:boostdiscord:1494304454546165890>' if active else '📋'} Booster Profile",
        description=f"**Member:** {member.mention}\n**Account:** {member}\n**User ID:** `{member.id}`",
        color=discord.Color.purple() if active else discord.Color.dark_grey(),
        timestamp=current_time(),
    )
    embed.set_thumbnail(url=member.display_avatar.url)

    if active:
        boost_text = "<a:boostdiscord:1494304454546165890> **Active booster**"
        start_text = f"<t:{int(start.timestamp())}:F>" if start else "Unknown"
        next_reward = start + timedelta(days=(earned + 1) * BOOST_PERIOD_DAYS) if start else None
        next_text = f"<t:{int(next_reward.timestamp())}:R> (<t:{int(next_reward.timestamp())}:F>)" if next_reward else "Unknown"
    else:
        boost_text = "🔴 **Not currently boosting**"
        start_text = "—"
        next_text = "—"

    embed.add_field(name="Boost status", value=boost_text, inline=True)
    embed.add_field(name="Boost started", value=start_text, inline=True)
    embed.add_field(name="Completed 30-day periods", value=str(earned), inline=True)
    embed.add_field(
        name="Monthly pack allowance",
        value=f"**{max(1, min(14, int(user.get('boost_count', 1))))} pack slot(s)**\n"
              "This is the configured reward allowance, not Discord's per-user boost count.",
        inline=False,
    )
    embed.add_field(name="Next 30-day reward", value=next_text, inline=False)

    orders = user.setdefault("orders", {})
    if orders:
        order_lines = []
        for key, order in sorted(orders.items(), key=lambda item: tuple(
            int(part) if part.isdigit() else 0 for part in item[0].split(":")
        )):
            pack = order.get("pack") or "No pack selected yet"
            order_lines.append(
                f"**Period {key.split(':')[0]} • Slot {key.split(':')[1]}** — "
                f"`{format_order_status(order.get('status'))}`\n"
                f"└ {pack}"
            )
        order_text = "\n".join(order_lines)
        if len(order_text) > 1024:
            order_text = order_text[:1000] + "\n…"
    else:
        order_text = "No pack orders recorded."
    embed.add_field(name="📦 Pack orders", value=order_text, inline=False)
    embed.set_footer(text="CHIMPU EDITCORD • Booster Management")
    return embed


class ModOrderSelect(discord.ui.Select):
    def __init__(self, member_id, orders):
        self.member_id = int(member_id)
        options = []
        for key, order in orders[:25]:
            period, slot = key.split(":", 1)
            pack = order.get("pack") or "No pack selected"
            options.append(discord.SelectOption(
                label=f"Period {period} • Slot {slot}",
                description=f"{pack[:70]} • {format_order_status(order.get('status'))}"[:100],
                value=key,
            ))
        super().__init__(
            placeholder="Select an ordered pack to deliver now...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id=f"mod_pack_select:{self.member_id}",
        )

    async def callback(self, interaction: discord.Interaction):
        if not is_mod(interaction.user if isinstance(interaction.user, discord.Member) else None):
            await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
            return
        self.view.selected_order_key = self.values[0]
        await interaction.response.send_message(
            f"Selected order `{self.values[0]}`. Press **Give them the pack now!** to continue.",
            ephemeral=True,
        )


class ModBoostProfileView(discord.ui.View):
    def __init__(self, member):
        super().__init__(timeout=300)
        self.member_id = member.id
        self.selected_order_key = None
        user = get_user_data(member.id)
        deliverable = [
            (key, order) for key, order in user.setdefault("orders", {}).items()
            if order.get("pack") and order.get("status") == "pending"
        ]
        deliverable.sort(key=lambda item: item[0])
        if deliverable:
            self.add_item(ModOrderSelect(member.id, deliverable[:25]))
        else:
            self.add_item(discord.ui.Button(
                label="No undelivered selected packs",
                style=discord.ButtonStyle.secondary,
                disabled=True,
            ))

    async def interaction_check(self, interaction):
        if not is_mod(interaction.user if isinstance(interaction.user, discord.Member) else None):
            await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
            return False
        return True

    @discord.ui.button(
        label="Give them the pack now!",
        style=discord.ButtonStyle.success,
        emoji="🎁",
        custom_id="mod_give_pack_now",
    )
    async def give_now(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.interaction_check(interaction):
            return
        if not self.selected_order_key:
            await interaction.response.send_message("Select one of their ordered packs first.", ephemeral=True)
            return
        member = await get_guild_member(self.member_id)
        if member is None:
            await interaction.response.send_message("❌ This member is no longer in the server.", ephemeral=True)
            return
        if not is_boosting(member):
            await interaction.response.send_message(
                "❌ This member is not currently boosting. Manual delivery is only available to active boosters.",
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            f"⚠️ **Confirm immediate delivery**\n\n"
            f"Deliver order `{self.selected_order_key}` to {member.mention} now, without waiting for the 30-day date?",
            view=ModGiveConfirmView(self.member_id, self.selected_order_key),
            ephemeral=True,
        )


class ModGiveConfirmView(discord.ui.View):
    def __init__(self, member_id, order_key_value):
        super().__init__(timeout=120)
        self.member_id = int(member_id)
        self.order_key_value = order_key_value

    async def interaction_check(self, interaction):
        if not is_mod(interaction.user if isinstance(interaction.user, discord.Member) else None):
            await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Yes, deliver now", style=discord.ButtonStyle.success, emoji="✅")
    async def confirm_delivery(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.interaction_check(interaction):
            return
        member = await get_guild_member(self.member_id)
        if member is None or not is_boosting(member):
            await interaction.response.edit_message(
                content="❌ The member is no longer an active booster. Nothing was delivered.",
                view=None,
            )
            return
        try:
            period_str, slot_str = self.order_key_value.split(":", 1)
            period, slot = int(period_str), int(slot_str)
        except (ValueError, TypeError):
            await interaction.response.edit_message(content="❌ Invalid order reference.", view=None)
            return

        await interaction.response.defer()
        delivered = await deliver_order(member, period, slot, force=True)
        if delivered:
            await interaction.edit_original_response(
                content=f"✅ Successfully delivered **Period {period} • Slot {slot}** to {member.mention} by DM.",
                view=None,
            )
            await log_member_action(
                member,
                "Manual Pack Delivery",
                f"**Member:** {member.mention}\n"
                f"**Moderator:** {interaction.user.mention}\n"
                f"**Order:** `{period}:{slot}`\n"
                f"**Pack:** `{get_order(get_user_data(member.id), period, slot).get('pack')}`\n"
                "**Delivery:** Moderator bypassed the 30-day wait.",
                "🎁",
            )
        else:
            await interaction.edit_original_response(
                content="❌ Delivery failed. The order may already be delivered, the member may have stopped boosting, or their DMs may be closed. Check the mod log.",
                view=None,
            )

    @discord.ui.button(label="No, cancel", style=discord.ButtonStyle.danger, emoji="✖️")
    async def cancel_delivery(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.interaction_check(interaction):
            return
        await interaction.response.edit_message(content="↩️ Manual delivery cancelled. No pack was sent.", view=None)


@bot.tree.command(name="boostprofile", description="MOD ONLY - View a member's booster profile and pack orders.")
@discord.app_commands.describe(member="The server member whose boost profile you want to view")
async def boostprofile(interaction: discord.Interaction, member: discord.Member):
    moderator = interaction.user if isinstance(interaction.user, discord.Member) else None
    if not is_mod(moderator):
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return
    if interaction.guild_id != GUILD_ID:
        await interaction.response.send_message("❌ Use this command in the configured server.", ephemeral=True)
        return
    view = ModBoostProfileView(member)
    await interaction.response.send_message(
        embed=build_boost_profile_embed(member),
        view=view,
        ephemeral=True,
    )


@bot.tree.command(name="boosters", description="MOD ONLY - List current server boosters and server boost totals.")
async def boosters(interaction: discord.Interaction):
    moderator = interaction.user if isinstance(interaction.user, discord.Member) else None
    if not is_mod(moderator):
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return
    guild = interaction.guild
    if guild is None or guild.id != GUILD_ID:
        await interaction.response.send_message("❌ Use this command in the configured server.", ephemeral=True)
        return

    try:
        await guild.chunk()
    except discord.HTTPException:
        pass

    active_members = [
        m for m in guild.members
        if not m.bot and m.premium_since is not None
    ]
    active_members.sort(key=lambda m: m.premium_since or current_time())

    embed = discord.Embed(
        title="<a:boostdiscord:1494304454546165890> Active Server Boosters",
        description=(
            f"<a:boostdiscord:1494304454546165890> **Active booster members:** {len(active_members)}\n"
            f"**Server boost total:** {guild.premium_subscription_count or 0}\n"
            f"**Server boost level:** {guild.premium_tier}"
        ),
        color=discord.Color.purple(),
        timestamp=current_time(),
    )
    if active_members:
        lines = [
            f"{m.mention} — boosting since <t:{int(m.premium_since.timestamp())}:R>"
            for m in active_members[:40]
        ]
        if len(active_members) > 40:
            lines.append(f"…and {len(active_members) - 40} more.")
        embed.add_field(name="Current boosters", value="\n".join(lines), inline=False)
    else:
        embed.add_field(name="Current boosters", value="No active boosters found.", inline=False)
    embed.set_footer(text="Use /boostprofile to inspect a member's pack orders.")
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="info", description="Show all booster bot commands and what they do.")
async def info(interaction: discord.Interaction):
    lines = [
        "**For members**",
        "`/boosterpack` — Open or check your booster pack order.",
        "",
        "**For moderators**",
        "`/boosters` — List active boosters and show the server's total boosts and boost level.",
        "`/boostprofile <member>` — View boost status, start date, monthly pack allowance, and every saved pack order. Includes the manual delivery button.",
        "`/booster-status` — Check your own booster/test status and order records.",
        "`/setboosts <member> <amount>` — Set how many monthly pack slots a member receives (1–14).",
        "`/setup-modlog` — Create the private booster mod-log channel.",
        "`/booster-test` — Start a temporary test boost for yourself.",
        "`/booster-test-deliver` — Simulate the 30-day wait and test delivery.",
        "`/booster-reset` — End test mode and restore your saved data.",
        "`/info` — Show this command guide.",
    ]
    embed = discord.Embed(
        title="📚 Booster Bot Command Guide",
        description="\n".join(lines),
        color=discord.Color.blurple(),
    )
    embed.set_footer(text="CHIMPU EDITCORD • Booster System")
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ============================================================
# RUN BOT
# ============================================================

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN environment variable is missing.")

bot.run(TOKEN)
