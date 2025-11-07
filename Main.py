# main.py
import os
import discord
from discord.ext import commands
from discord.utils import get
import asyncio
from keep_alive import keep_alive

# ==================== CONFIG (EDIT HERE) ====================
PREFIX = "."                                # <- change prefix here if you want
ALLOWED_ROLES = ["Owner", "Admin", "Moderator"]  # <- add or remove role NAMES allowed to use moderation commands
WARN_ROLE_NAME = "Warned"                   # <- role given by .7dirask
MUTED_ROLE_NAME = "Muted"                   # <- role name used by .skt (chat mute)
TEMP_CATEGORY_NAME = "🎙️ Temp Voices"      # <- category for temp vcs
MAIN_CHANNEL_NAME = "🎧 Create Voice"       # <- main join channel name (create it or code will create)
# TOKEN is read from environment variable 'TOKEN' (DON'T put token here in code)
# In Replit: set a Secret named TOKEN with your bot token
# =========================================================

intents = discord.Intents.all()
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

# ----------------- Helper checks & funcs -----------------
def has_allowed_role_or_admin():
    async def predicate(ctx):
        # owner or administrator bypass
        if ctx.author == ctx.guild.owner or ctx.author.guild_permissions.administrator:
            return True
        # check roles by NAME
        for role in ctx.author.roles:
            if role.name in ALLOWED_ROLES:
                return True
        await ctx.send("🚫 Ma 3ndkch permission (admin/owner/allowed role required).", delete_after=8)
        return False
    return commands.check(predicate)

async def get_or_create_muted_role(guild):
    role = get(guild.roles, name=MUTED_ROLE_NAME)
    if role is None:
        role = await guild.create_role(name=MUTED_ROLE_NAME, color=discord.Color.dark_gray())
        # set default channel perms for the role
        for ch in guild.channels:
            try:
                await ch.set_permissions(role, send_messages=False, speak=False, add_reactions=False)
            except Exception:
                pass
    return role

async def get_or_create_warn_role(guild):
    role = get(guild.roles, name=WARN_ROLE_NAME)
    if role is None:
        role = await guild.create_role(name=WARN_ROLE_NAME, color=discord.Color.orange())
    return role

async def ensure_temp_category(guild):
    category = get(guild.categories, name=TEMP_CATEGORY_NAME)
    if category is None:
        category = await guild.create_category(TEMP_CATEGORY_NAME)
    main_vc = get(category.voice_channels, name=MAIN_CHANNEL_NAME)
    if main_vc is None:
        main_vc = await category.create_voice_channel(MAIN_CHANNEL_NAME)
    return category, main_vc

def is_temp_voice(channel):
    return channel and channel.category and channel.category.name == TEMP_CATEGORY_NAME and channel.name.startswith("🎧 Voice -")

# ----------------- On ready -----------------
@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user} (id: {bot.user.id})")
    for g in bot.guilds:
        await ensure_temp_category(g)

# ----------------- Temp voice creation & cleanup -----------------
@bot.event
async def on_voice_state_update(member, before, after):
    guild = member.guild
    category, main_channel = await ensure_temp_category(guild)

    # Create temp VC + linked text panel when user joins main channel
    if after.channel == main_channel:
        display = member.display_name.replace(" ", "-")
        vc_name = f"🎧 Voice - {member.display_name}"
        txt_name = f"voice-{display}".lower()

        # overwrites: allow default to connect, owner to manage
        overwrites_vc = {
            guild.default_role: discord.PermissionOverwrite(connect=True, view_channel=True),
            member: discord.PermissionOverwrite(manage_channels=True, connect=True, mute_members=True)
        }
        temp_vc = await guild.create_voice_channel(vc_name, category=category, overwrites=overwrites_vc)

        overwrites_txt = {
            guild.default_role: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            member: discord.PermissionOverwrite(manage_channels=True, read_messages=True, send_messages=True)
        }
        temp_txt = await guild.create_text_channel(f"💬 {txt_name}", category=category, overwrites=overwrites_txt)

        # try to move user
        try:
            await member.move_to(temp_vc)
        except Exception:
            pass

        # send panel (embed + buttons) in text channel
        embed = discord.Embed(
            title="🎛️ Panel Ta7akom Dyalk",
            description=f"مرحبا {member.mention}!\nButtons: 🔒 Lock • 🔓 Unlock • 🗑️ Delete • 👑 Transfer • 👥 Limit\nو تقدر تستعمل .v commands داخل القناة الصوتية كذلك.",
            color=discord.Color.purple()
        )
        view = VoicePanel(owner_id=member.id, voice_channel_id=temp_vc.id, text_channel_id=temp_txt.id)
        await temp_txt.send(embed=embed, view=view)

    # Cleanup: if someone left a temp vc and it's empty -> delete vc + linked text
    if before.channel and is_temp_voice(before.channel):
        chan = before.channel
        if len(chan.members) == 0:
            # try to find linked text channel in same category by prefix "💬 voice-"
            linked_txt = None
            for c in chan.category.text_channels:
                if c.name.startswith("voice-") or c.name.startswith("💬 "):
                    # a simple heuristic: same owner name fragment
                    linked_txt = c
                    break
            try:
                await chan.delete()
            except Exception:
                pass
            if linked_txt:
                try:
                    await linked_txt.delete()
                except Exception:
                    pass

# ----------------- Voice Panel (Buttons) -----------------
class VoicePanel(discord.ui.View):
    def __init__(self, owner_id: int, voice_channel_id: int, text_channel_id: int):
        super().__init__(timeout=None)
        self.owner_id = owner_id
        self.voice_channel_id = voice_channel_id
        self.text_channel_id = text_channel_id

    def get_voice_and_text(self, guild):
        vc = guild.get_channel(self.voice_channel_id)
        txt = guild.get_channel(self.text_channel_id)
        return vc, txt

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("🚫 Hadi machi lqana dyalk!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="🔒 Lock", style=discord.ButtonStyle.danger)
    async def lock_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc, _ = self.get_voice_and_text(interaction.guild)
        await vc.set_permissions(interaction.guild.default_role, connect=False)
        await interaction.response.send_message("🔒 Lqana tsddat!", ephemeral=True)

    @discord.ui.button(label="🔓 Unlock", style=discord.ButtonStyle.success)
    async def unlock_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc, _ = self.get_voice_and_text(interaction.guild)
        await vc.set_permissions(interaction.guild.default_role, connect=True)
        await interaction.response.send_message("🔓 Lqana t7llet!", ephemeral=True)

    @discord.ui.button(label="🗑️ Delete", style=discord.ButtonStyle.secondary)
    async def delete_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc, txt = self.get_voice_and_text(interaction.guild)
        await interaction.response.send_message("🗑️ Lqana tms7at!", ephemeral=True)
        try:
            await vc.delete()
        except Exception:
            pass
        try:
            await txt.delete()
        except Exception:
            pass

    @discord.ui.button(label="👑 Transfer", style=discord.ButtonStyle.primary)
    async def transfer_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("👑 Mention chi wa7ed daba (30s).", ephemeral=True)
        try:
            msg = await bot.wait_for(
                "message",
                check=lambda m: m.author == interaction.user and len(m.mentions) > 0 and m.channel.id == self.text_channel_id,
                timeout=30
            )
            new_owner = msg.mentions[0]
            self.owner_id = new_owner.id
            vc, txt = self.get_voice_and_text(interaction.guild)
            # update overwrites
            if vc:
                await vc.set_permissions(new_owner, manage_channels=True, connect=True, mute_members=True)
            if txt:
                await txt.set_permissions(new_owner, manage_messages=True, read_messages=True, send_messages=True)
            await interaction.followup.send(f"✅ Daba {new_owner.mention} howa lowner jdiiid!", ephemeral=True)
        except asyncio.TimeoutError:
            await interaction.followup.send("⌛ Timeout! Ma jabti mention.", ephemeral=True)

    @discord.ui.button(label="👥 Limit", style=discord.ButtonStyle.blurple)
    async def limit_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc, _ = self.get_voice_and_text(interaction.guild)
        await interaction.response.send_message("👥 Ch7al men wa7ed bghiti (1-99)? ktb ra9m f had channel (30s).", ephemeral=True)
        try:
            msg = await bot.wait_for(
                "message",
                check=lambda m: m.author == interaction.user and m.channel.id == self.text_channel_id and m.content.isdigit(),
                timeout=30
            )
            limit = int(msg.content)
            if 1 <= limit <= 99:
                await vc.edit(user_limit=limit)
                await interaction.followup.send(f"✅ Lqana limit t7det f {limit} members!", ephemeral=True)
            else:
                await interaction.followup.send("⚠️ Limit khass ykon bin 1 o 99!", ephemeral=True)
        except asyncio.TimeoutError:
            await interaction.followup.send("⌛ Timeout! Ma ktbti walo.", ephemeral=True)

# ----------------- Moderation commands (roles/admins only) -----------------
@bot.command(name="skt")
@has_allowed_role_or_admin()
async def skt(ctx, member: discord.Member):
    """.skt -> chat mute (assign Muted role)"""
    role = await get_or_create_muted_role(ctx.guild)
    await member.add_roles(role)
    await ctx.send(f"🔇 {member.mention} tskt f chat.", delete_after=8)

@bot.command(name="hdr")
@has_allowed_role_or_admin()
async def hdr(ctx, member: discord.Member):
    """.hdr -> unmute chat"""
    role = get(ctx.guild.roles, name=MUTED_ROLE_NAME)
    if role and role in member.roles:
        await member.remove_roles(role)
        await ctx.send(f"🔈 {member.mention} yla hdr daba.", delete_after=8)
    else:
        await ctx.send("⚠️ Ma kan 7tta mute 3ndo.", delete_after=8)

@bot.command(name="vskt")
@has_allowed_role_or_admin()
async def vskt(ctx, member: discord.Member):
    """.vskt -> mute voice"""
    try:
        await member.edit(mute=True)
        await ctx.send(f"🎙️ {member.mention} tskt f voice.", delete_after=8)
    except Exception as e:
        await ctx.send(f"⚠️ Ma qdritsh nmuti: {e}", delete_after=8)

@bot.command(name="vhdr")
@has_allowed_role_or_admin()
async def vhdr(ctx, member: discord.Member):
    """.vhdr -> unmute voice"""
    try:
        await member.edit(mute=False)
        await ctx.send(f"🎙️ {member.mention} hdr f voice.", delete_after=8)
    except Exception as e:
        await ctx.send(f"⚠️ Ma qdritsh nhdr: {e}", delete_after=8)

@bot.command(name="bslama")
@has_allowed_role_or_admin()
async def bslama(ctx, member: discord.Member, *, reason: str = "No reason"):
    """.bslama -> kick"""
    try:
        await member.kick(reason=reason)
        await ctx.send(f"👢 {member.mention} bslama. Reason: {reason}")
    except Exception as e:
        await ctx.send(f"⚠️ Error: {e}")

@bot.command(name="tla7")
@has_allowed_role_or_admin()
async def tla7(ctx, member: discord.Member, *, reason: str = "No reason"):
    """.tla7 -> ban"""
    try:
        await member.ban(reason=reason)
        await ctx.send(f"🔨 {member.mention} tla7. Reason: {reason}")
    except Exception as e:
        await ctx.send(f"⚠️ Error: {e}")

@bot.command(name="7dirask")
@has_allowed_role_or_admin()
async def warn_cmd(ctx, member: discord.Member, *, reason: str = "No reason"):
    """.7dirask -> give warn role"""
    role = await get_or_create_warn_role(ctx.guild)
    await member.add_roles(role)
    await ctx.send(f"⚠️ {member.mention} t3tah warn. Reason: {reason}")

# ----------------- Status command -----------------
@bot.command(name="status")
async def status_cmd(ctx):
    guild = ctx.guild
    total_members = guild.member_count
    online_members = sum(1 for m in guild.members if m.status != discord.Status.offline)
    voice_members = sum(len(vc.members) for vc in guild.voice_channels)
    bots_count = sum(1 for m in guild.members if m.bot)

    embed = discord.Embed(
        title=f"📊 حالة السيرفر: {guild.name}",
        description="ها شنو واقع دابا 👇",
        color=discord.Color.purple()
    )
    embed.add_field(name="👥 كامل الأعضاء", value=str(total_members), inline=True)
    embed.add_field(name="🟢 المتصلين", value=str(online_members), inline=True)
    embed.add_field(name="🎧 فـ Voice", value=str(voice_members), inline=True)
    embed.add_field(name="🤖 البوتات", value=str(bots_count), inline=True)
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    await ctx.send(embed=embed)

# ----------------- .v group (usable by anyone inside their temp voice) -----------------
def ensure_in_temp_voice(ctx):
    vc = ctx.author.voice.channel if ctx.author.voice else None
    if vc and is_temp_voice(vc):
        return vc
    return None

@bot.group(name="v", invoke_without_command=True)
async def v_group(ctx):
    await ctx.send("Use .v <subcommand>. (reject/limit/lock/unlock/enable/disable/lockchat)", delete_after=8)

@v_group.command(name="reject")
async def v_reject(ctx, target: discord.Member):
    """.v reject @member -> disconnect target from current temp voice"""
    vc = ensure_in_temp_voice(ctx)
    if not vc:
        return await ctx.send("⚠️ Khask tkoun f temp voice باش tist3mel هاد command.")
    if target and target.voice and target.voice.channel == vc:
        try:
            await target.move_to(None)
            await ctx.send(f"⛔ {target.mention} ttrejecta mn lvoice.", delete_after=8)
        except Exception as e:
            await ctx.send(f"⚠️ Error: {e}", delete_after=8)
    else:
        await ctx.send("⚠️ Hada member makanch f lvoice.", delete_after=8)

@v_group.command(name="limit")
async def v_limit(ctx, limit: int):
    """.v limit <num>"""
    vc = ensure_in_temp_voice(ctx)
    if not vc:
        return await ctx.send("⚠️ Khask tkoun f temp voice.")
    if 1 <= limit <= 99:
        await vc.edit(user_limit=limit)
        await ctx.send(f"✅ Limit t7det f {limit}.", delete_after=8)
    else:
        await ctx.send("⚠️ Limit khass ykon bin 1 o 99.", delete_after=8)

@v_group.command(name="lock")
async def v_lock(ctx):
    """.v lock -> lock voice"""
    vc = ensure_in_temp_voice(ctx)
    if not vc:
        return await ctx.send("⚠️ Khask tkoun f temp voice.")
    await vc.set_permissions(ctx.guild.default_role, connect=False)
    await ctx.send("🔒 Voice locked.", delete_after=8)

@v_group.command(name="unlock")
async def v_unlock(ctx):
    """.v unlock -> unlock voice"""
    vc = ensure_in_temp_voice(ctx)
    if not vc:
        return await ctx.send("⚠️ Khask tkoun f temp voice.")
    await vc.set_permissions(ctx.guild.default_role, connect=True)
    await ctx.send("🔓 Voice unlocked.", delete_after=8)

@v_group.command(name="enable")
async def v_enable(ctx, member: discord.Member):
    """.v enable @member -> allow specific member to connect"""
    vc = ensure_in_temp_voice(ctx)
    if not vc:
        return await ctx.send("⚠️ Khask tkoun f temp voice.")
    await vc.set_permissions(member, connect=True)
    await ctx.send(f"✅ {member.mention} m9boul f lvoice daba.", delete_after=8)

@v_group.command(name="disable")
async def v_disable(ctx, member: discord.Member):
    """.v disable @member -> prevent specific member from connecting"""
    vc = ensure_in_temp_voice(ctx)
    if not vc:
        return await ctx.send("⚠️ Khask tkoun f temp voice.")
    await vc.set_permissions(member, connect=False)
    await ctx.send(f"⛔ {member.mention} mmsoud mn lvoice.", delete_after=8)

@v_group.command(name="lockchat")
async def v_lockchat(ctx):
    """.v lockchat -> toggle linked text chat send_messages for @everyone"""
    vc = ensure_in_temp_voice(ctx)
    if not vc:
        return await ctx.send("⚠️ Khask tkoun f temp voice.")
    linked_txt = None
    for c in vc.category.text_channels:
        if c.name.startswith("voice-") or c.name.startswith("💬 "):
            linked_txt = c
            break
    if linked_txt is None:
        return await ctx.send("⚠️ Ma l9itsh linked text channel.", delete_after=8)

    perm = linked_txt.permissions_for(ctx.guild.default_role).send_messages
    await linked_txt.set_permissions(ctx.guild.default_role, send_messages=not perm)
    state = "locked" if perm else "unlocked"
    await ctx.send(f"💬 Chat {state}.", delete_after=8)

# ----------------- Run -----------------
if __name__ == "__main__":
    # start keep alive server (for Replit + UptimeRobot)
    keep_alive()

    TOKEN = os.environ.get("TOKEN")
    if not TOKEN:
        print("ERROR: TOKEN not found in environment variables. In Replit, add a secret named TOKEN with your bot token.")
    else:
        bot.run(TOKEN)
