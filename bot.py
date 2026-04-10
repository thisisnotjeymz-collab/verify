import os
import json
import asyncio
from datetime import datetime
from typing import Optional

import discord
from discord.ext import commands

# =========================
# Config
# =========================
TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID", "0"))
VERIFIED_ROLE_ID = int(os.getenv("VERIFIED_ROLE_ID", "0"))
STAFF_ROLE_ID = int(os.getenv("STAFF_ROLE_ID", "0"))
VERIFY_CHANNEL_ID = int(os.getenv("VERIFY_CHANNEL_ID", "0"))
LOG_CHANNEL_ID = int(os.getenv("LOG_CHANNEL_ID", "0"))
DATA_DIR = os.getenv("DATA_DIR", "./data")
DATA_FILE = os.path.join(DATA_DIR, "verifications.json")

SUPPORTED_GAMES = [
    "Roblox",
    "Mobile Legends",
    "Valorant",
    "Call of Duty Mobile",
    "League of Legends",
    "Free Fire",
    "Minecraft",
    "Other",
]

if not TOKEN:
    raise RuntimeError("Missing DISCORD_TOKEN in environment variables.")

os.makedirs(DATA_DIR, exist_ok=True)

intents = discord.Intents.default()
intents.guilds = True
intents.members = True
intents.message_content = False

bot = commands.Bot(command_prefix="!", intents=intents)


def load_data() -> dict:
    if not os.path.exists(DATA_FILE):
        return {"submissions": {}, "pending": []}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"submissions": {}, "pending": []}


def save_data(data: dict) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def is_staff(member: discord.Member) -> bool:
    if member.guild_permissions.administrator:
        return True
    if STAFF_ROLE_ID and any(role.id == STAFF_ROLE_ID for role in member.roles):
        return True
    return False


class ApprovalView(discord.ui.View):
    def __init__(self, user_id: int):
        super().__init__(timeout=None)
        self.user_id = user_id

    @discord.ui.button(label="Approve", style=discord.ButtonStyle.success, custom_id="verify_approve")
    async def approve_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
            await interaction.response.send_message("You do not have permission to approve verifications.", ephemeral=True)
            return

        guild = interaction.guild
        if guild is None:
            await interaction.response.send_message("Guild not found.", ephemeral=True)
            return

        member = guild.get_member(self.user_id)
        if member is None:
            await interaction.response.send_message("User not found in this server.", ephemeral=True)
            return

        data = load_data()
        submission = data["submissions"].get(str(self.user_id))
        if not submission:
            await interaction.response.send_message("No submission found for this user.", ephemeral=True)
            return

        verified_role = guild.get_role(VERIFIED_ROLE_ID)
        if verified_role is None:
            await interaction.response.send_message("Verified role not found. Check VERIFIED_ROLE_ID.", ephemeral=True)
            return

        try:
            await member.add_roles(verified_role, reason=f"Approved by {interaction.user}")
        except discord.Forbidden:
            await interaction.response.send_message("I can't add the role. Check my role position and permissions.", ephemeral=True)
            return

        submission["status"] = "approved"
        submission["reviewed_by"] = str(interaction.user)
        submission["reviewed_at"] = datetime.utcnow().isoformat()
        data["submissions"][str(self.user_id)] = submission
        data["pending"] = [uid for uid in data["pending"] if uid != self.user_id]
        save_data(data)

        embed = discord.Embed(
            title="Verification Approved",
            description=f"{member.mention} is now verified.",
            color=discord.Color.green(),
            timestamp=datetime.utcnow(),
        )
        embed.add_field(name="Game", value=submission.get("game", "N/A"), inline=True)
        embed.add_field(name="Username / ID", value=submission.get("username", "N/A"), inline=True)
        embed.add_field(name="Reviewed by", value=interaction.user.mention, inline=False)

        for child in self.children:
            child.disabled = True

        await interaction.response.edit_message(embed=embed, view=self)

        try:
            await member.send(f"Your verification for **{submission.get('game', 'Unknown Game')}** was approved in **{guild.name}**.")
        except Exception:
            pass

    @discord.ui.button(label="Deny", style=discord.ButtonStyle.danger, custom_id="verify_deny")
    async def deny_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
            await interaction.response.send_message("You do not have permission to deny verifications.", ephemeral=True)
            return

        data = load_data()
        submission = data["submissions"].get(str(self.user_id))
        if not submission:
            await interaction.response.send_message("No submission found for this user.", ephemeral=True)
            return

        submission["status"] = "denied"
        submission["reviewed_by"] = str(interaction.user)
        submission["reviewed_at"] = datetime.utcnow().isoformat()
        data["submissions"][str(self.user_id)] = submission
        data["pending"] = [uid for uid in data["pending"] if uid != self.user_id]
        save_data(data)

        member = interaction.guild.get_member(self.user_id) if interaction.guild else None

        embed = discord.Embed(
            title="Verification Denied",
            description=f"User ID `{self.user_id}` was denied.",
            color=discord.Color.red(),
            timestamp=datetime.utcnow(),
        )
        embed.add_field(name="Game", value=submission.get("game", "N/A"), inline=True)
        embed.add_field(name="Username / ID", value=submission.get("username", "N/A"), inline=True)
        embed.add_field(name="Reviewed by", value=interaction.user.mention, inline=False)

        for child in self.children:
            child.disabled = True

        await interaction.response.edit_message(embed=embed, view=self)

        if member:
            try:
                await member.send(f"Your verification for **{submission.get('game', 'Unknown Game')}** was denied in **{interaction.guild.name}**. Please submit again with clearer proof.")
            except Exception:
                pass


class VerificationModal(discord.ui.Modal, title="Submit Verification"):
    def __init__(self, game_name: str):
        super().__init__()
        self.game_name = game_name

        self.username = discord.ui.TextInput(
            label="Game Username / IGN / ID",
            placeholder="Example: Your Roblox username or ML ID",
            max_length=100,
            required=True,
        )
        self.profile_link = discord.ui.TextInput(
            label="Profile Link / Proof Link",
            placeholder="Paste Roblox profile, game profile, screenshot link, or any proof",
            style=discord.TextStyle.paragraph,
            max_length=400,
            required=False,
        )
        self.extra_note = discord.ui.TextInput(
            label="Extra Note",
            placeholder="Optional: explain your proof here",
            style=discord.TextStyle.paragraph,
            max_length=300,
            required=False,
        )

        self.add_item(self.username)
        self.add_item(self.profile_link)
        self.add_item(self.extra_note)

    async def on_submit(self, interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("This can only be used in a server.", ephemeral=True)
            return

        data = load_data()
        submission = {
            "user_id": interaction.user.id,
            "user_tag": str(interaction.user),
            "game": self.game_name,
            "username": str(self.username),
            "profile_link": str(self.profile_link) if self.profile_link else "",
            "extra_note": str(self.extra_note) if self.extra_note else "",
            "status": "pending",
            "submitted_at": datetime.utcnow().isoformat(),
        }
        data["submissions"][str(interaction.user.id)] = submission
        if interaction.user.id not in data["pending"]:
            data["pending"].append(interaction.user.id)
        save_data(data)

        log_channel = interaction.guild.get_channel(LOG_CHANNEL_ID)
        if log_channel and isinstance(log_channel, discord.TextChannel):
            embed = discord.Embed(
                title="New Verification Submission",
                color=discord.Color.blurple(),
                timestamp=datetime.utcnow(),
            )
            embed.add_field(name="User", value=f"{interaction.user.mention} (`{interaction.user.id}`)", inline=False)
            embed.add_field(name="Game", value=self.game_name, inline=True)
            embed.add_field(name="Username / ID", value=str(self.username), inline=True)
            embed.add_field(name="Proof Link", value=str(self.profile_link) or "None", inline=False)
            embed.add_field(name="Note", value=str(self.extra_note) or "None", inline=False)
            embed.set_footer(text="Use the buttons below to approve or deny.")
            await log_channel.send(embed=embed, view=ApprovalView(interaction.user.id))

        await interaction.response.send_message(
            f"Your **{self.game_name}** verification was submitted. Please wait for staff approval.",
            ephemeral=True,
        )


class GameSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label=game, description=f"Verify using {game}")
            for game in SUPPORTED_GAMES
        ]
        super().__init__(
            placeholder="Choose a game to verify",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="game_verify_select",
        )

    async def callback(self, interaction: discord.Interaction):
        selected_game = self.values[0]
        await interaction.response.send_modal(VerificationModal(selected_game))


class VerifyPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(GameSelect())


@bot.event
async def on_ready():
    bot.add_view(VerifyPanel())
    print(f"Logged in as {bot.user} ({bot.user.id})")
    try:
        synced = await bot.tree.sync(guild=discord.Object(id=GUILD_ID)) if GUILD_ID else await bot.tree.sync()
        print(f"Synced {len(synced)} slash command(s)")
    except Exception as e:
        print(f"Slash sync failed: {e}")


@bot.tree.command(name="verifypanel", description="Send the verification panel", guild=discord.Object(id=GUILD_ID) if GUILD_ID else None)
async def verifypanel(interaction: discord.Interaction):
    if not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
        await interaction.response.send_message("Only staff can use this command.", ephemeral=True)
        return

    embed = discord.Embed(
        title="Game Verification",
        description=(
            "Choose your game below and submit your username, ID, or proof link.\n\n"
            "**Supported:** Roblox, Mobile Legends, Valorant, CODM, LoL, Free Fire, Minecraft, and more.\n"
            "This setup uses **staff approval** so it works for almost any game."
        ),
        color=discord.Color.blurple(),
    )
    embed.set_footer(text="After staff approval, you will receive the verified role.")
    await interaction.response.send_message("Verification panel sent.", ephemeral=True)
    await interaction.channel.send(embed=embed, view=VerifyPanel())


@bot.tree.command(name="verifyme", description="Check your current verification status", guild=discord.Object(id=GUILD_ID) if GUILD_ID else None)
async def verifyme(interaction: discord.Interaction):
    data = load_data()
    submission = data["submissions"].get(str(interaction.user.id))
    if not submission:
        await interaction.response.send_message("You have no verification submission yet.", ephemeral=True)
        return

    embed = discord.Embed(title="Your Verification Status", color=discord.Color.gold())
    embed.add_field(name="Game", value=submission.get("game", "N/A"), inline=True)
    embed.add_field(name="Username / ID", value=submission.get("username", "N/A"), inline=True)
    embed.add_field(name="Status", value=submission.get("status", "unknown").title(), inline=True)
    embed.add_field(name="Proof Link", value=submission.get("profile_link") or "None", inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="resendpanel", description="Resend verification panel to the verify channel", guild=discord.Object(id=GUILD_ID) if GUILD_ID else None)
async def resendpanel(interaction: discord.Interaction):
    if not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
        await interaction.response.send_message("Only staff can use this command.", ephemeral=True)
        return

    channel = interaction.guild.get_channel(VERIFY_CHANNEL_ID) if interaction.guild else None
    if not channel or not isinstance(channel, discord.TextChannel):
        await interaction.response.send_message("Verify channel not found. Check VERIFY_CHANNEL_ID.", ephemeral=True)
        return

    embed = discord.Embed(
        title="Game Verification",
        description="Choose a game from the dropdown and submit your username or proof.",
        color=discord.Color.blue(),
    )
    await channel.send(embed=embed, view=VerifyPanel())
    await interaction.response.send_message(f"Panel sent to {channel.mention}", ephemeral=True)


bot.run(TOKEN)
