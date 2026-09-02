import os
import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()


# ============================================================
# CONFIGURATION
# ============================================================

# Your Verified role ID
VERIFIED_ROLE_ID = 1544588832089972746


# Trusted people
# Discord User ID : Real Name
FRIENDS = {
    1461342629030531119: "Nishesh",
    1466018099835830402: "Vishesh",
    1209399537244971049: "Taksheel",
}


# ============================================================
# BOT SETUP
# ============================================================

intents = discord.Intents.default()

intents.message_content = True
intents.members = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)


# ============================================================
# NAME VERIFICATION POPUP
# ============================================================

class NameModal(discord.ui.Modal):

    def __init__(self, selected_user_id):

        super().__init__(
            title="Friend Verification"
        )

        self.selected_user_id = selected_user_id

        self.name_input = discord.ui.TextInput(
            label="What's their real name?",
            placeholder="Enter their real name...",
            required=True,
            min_length=1,
            max_length=50
        )

        self.add_item(self.name_input)


    async def on_submit(self, interaction: discord.Interaction):

        entered_name = self.name_input.value.strip().casefold()

        correct_name = FRIENDS.get(
            self.selected_user_id
        )


        # Something went wrong
        if correct_name is None:

            await interaction.response.send_message(
                "❌ Something went wrong. Please contact an admin.",
                ephemeral=True
            )

            return


        # ====================================================
        # CORRECT NAME
        # ====================================================

        if entered_name == correct_name.casefold():

            role = interaction.guild.get_role(
                VERIFIED_ROLE_ID
            )


            # Role doesn't exist
            if role is None:

                await interaction.response.send_message(
                    "❌ I couldn't find the Verified role.",
                    ephemeral=True
                )

                return


            # Already verified
            if role in interaction.user.roles:

                await interaction.response.send_message(
                    "✅ You're already verified!",
                    ephemeral=True
                )

                return


            try:

                await interaction.user.add_roles(
                    role,
                    reason="Successful friend verification"
                )


                await interaction.response.send_message(
                    "✅ **Verification successful!**\n\n"
                    "You have been given the **Verified** role.",
                    ephemeral=True
                )


                print(
                    f"[VERIFIED] "
                    f"{interaction.user} verified successfully."
                )


            except discord.Forbidden:

                await interaction.response.send_message(
                    "❌ I can't give you the Verified role.\n"
                    "Please contact an administrator.",
                    ephemeral=True
                )


        # ====================================================
        # WRONG NAME
        # ====================================================

        else:

            await interaction.response.send_message(
                "❌ **Verification failed.**\n\n"
                "The name you entered was incorrect.",
                ephemeral=True
            )


            print(
                f"[FAILED] "
                f"{interaction.user} failed verification."
            )


# ============================================================
# FRIEND DROPDOWN
# ============================================================

class FriendSelect(discord.ui.Select):

    def __init__(self, guild):

        options = []


        for user_id in FRIENDS:

            member = guild.get_member(user_id)


            if member:

                display_name = member.display_name

            else:

                display_name = f"Unknown Member"


            options.append(
                discord.SelectOption(
                    label=display_name[:100],
                    value=str(user_id),
                    description="Select this person if you know them"
                )
            )


        super().__init__(
            placeholder="Select someone you know...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="friend_select"
        )


    async def callback(
        self,
        interaction: discord.Interaction
    ):

        selected_user_id = int(
            self.values[0]
        )


        # Check that the selected person exists
        if selected_user_id not in FRIENDS:

            await interaction.response.send_message(
                "❌ Invalid selection.",
                ephemeral=True
            )

            return


        # Open name popup
        await interaction.response.send_modal(
            NameModal(selected_user_id)
        )


# ============================================================
# FRIEND SELECT VIEW
# ============================================================

class FriendSelectView(discord.ui.View):

    def __init__(self, guild):

        super().__init__(
            timeout=180
        )

        self.add_item(
            FriendSelect(guild)
        )


# ============================================================
# VERIFY BUTTON
# ============================================================

class VerifyButton(discord.ui.Button):

    def __init__(self):

        super().__init__(
            label="Verify",
            emoji="🔐",
            style=discord.ButtonStyle.green,
            custom_id="verify_button"
        )


    async def callback(
        self,
        interaction: discord.Interaction
    ):

        role = interaction.guild.get_role(
            VERIFIED_ROLE_ID
        )


        # Check role exists
        if role is None:

            await interaction.response.send_message(
                "❌ The Verified role could not be found.",
                ephemeral=True
            )

            return


        # Check if already verified
        if role in interaction.user.roles:

            await interaction.response.send_message(
                "✅ You're already verified!",
                ephemeral=True
            )

            return


        # Show friend selection
        await interaction.response.send_message(
            "### 👥 Who do you know?\n\n"
            "Select the person you know from the list below.\n\n"
            "After selecting them, you'll be asked for "
            "their real name.",
            view=FriendSelectView(
                interaction.guild
            ),
            ephemeral=True
        )


# ============================================================
# MAIN VERIFICATION PANEL
# ============================================================

class VerifyPanel(discord.ui.View):

    def __init__(self):

        super().__init__(
            timeout=None
        )

        self.add_item(
            VerifyButton()
        )


# ============================================================
# BOT READY
# ============================================================

@bot.event
async def on_ready():

    # Make the Verify button continue working
    # even after the bot restarts.
    bot.add_view(
        VerifyPanel()
    )


    print("========================================")
    print(f"Bot is online as {bot.user}")
    print(f"Bot ID: {bot.user.id}")
    print("Verification system loaded")
    print("========================================")


# ============================================================
# VERIFICATION SETUP COMMAND
# ============================================================

@bot.command()
@commands.has_permissions(administrator=True)
async def verifysetup(ctx):

    embed = discord.Embed(
        title="🔐 Friend Verification",
        description=(
            "Welcome to the private server!\n\n"

            "This server is only for trusted friends, "
            "so you'll need to complete a quick verification.\n\n"

            "**How it works:**\n"
            "👥 Select someone you know\n"
            "📝 Enter their real name\n"
            "✅ Get verified if your answer is correct\n\n"

            "Click the **Verify** button below to begin."
        )
    )


    embed.set_footer(
        text="Private Friend Verification"
    )


    await ctx.channel.send(
        embed=embed,
        view=VerifyPanel()
    )


    # Delete the setup command
    try:

        await ctx.message.delete()

    except:

        pass


# ============================================================
# PURGE USER COMMAND
# ============================================================

@bot.command()
@commands.has_permissions(
    manage_messages=True
)
async def purgeuser(
    ctx,
    member: discord.Member
):

    # Delete command
    try:

        await ctx.message.delete()

    except:

        pass


    total_deleted = 0


    # Go through every text channel
    for channel in ctx.guild.text_channels:

        try:

            deleted_here = 0


            async for message in channel.history(
                limit=None
            ):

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


        await result.delete(
            delay=10
        )


    except:

        pass


# ============================================================
# ERROR HANDLING
# ============================================================

@bot.event
async def on_command_error(
    ctx,
    error
):

    if isinstance(
        error,
        commands.MissingPermissions
    ):

        await ctx.send(
            "❌ You don't have permission to use this command.",
            delete_after=5
        )


    elif isinstance(
        error,
        commands.MissingRequiredArgument
    ):

        await ctx.send(
            "❌ Usage: `!purgeuser @user`",
            delete_after=5
        )


    elif isinstance(
        error,
        commands.MemberNotFound
    ):

        await ctx.send(
            "❌ I couldn't find that member.",
            delete_after=5
        )


    elif isinstance(
        error,
        commands.CommandNotFound
    ):

        return


    else:

        print(
            f"Error: {error}"
        )


# ============================================================
# START BOT
# ============================================================

TOKEN = os.environ["BOT_TOKEN"]

bot.run(TOKEN)
