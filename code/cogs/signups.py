# cogs/signups.py
import disnake
from disnake.ext import commands

from core.state import GamePhase
from core.serverdata import Serverdata, ChannelIDs, CategoryIDs, RoleIDs
from core.utils import log, update_player_list
from core.db import save_player_to_database, load_players_from_database, delete_players, del_player
from game.player import Player

VALID_CHARS = "0123456789abcdefghijklmnopqrstuvwxyz"

empty_signup_message = f"""# List of All Players

**Players Signed Up**: 0/{Serverdata.num_players}
​"""


class Signups(commands.Cog):
    """Commands available while signups are open."""

    # admin commands that must work outside the signup phase
    ALWAYS_ALLOWED = ("resume_signups", "reset_signups")

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def cog_check(self, ctx: commands.Context) -> bool:
        if ctx.command.name in self.ALWAYS_ALLOWED:
            return True
        if self.bot.session.state is not GamePhase.SIGNUPS:
            raise commands.CheckFailure("Signups aren't open right now.")
        return True

    # --- setup helpers ------------------------------------------------
    # This used to live in on_ready, which only runs when the bot connects,
    # so >startsignups never actually set anything up. It now runs on demand.

    async def _set_presence(self) -> None:
        await self.bot.change_presence(
            activity=disnake.Game(name=f"{len(self.bot.session.players)} Signups!")
        )

    async def _reset_player_list_message(self) -> None:
        channel = self.bot.get_channel(ChannelIDs.player_list.value)
        if channel is None:
            await log(self.bot, "Player list channel not found — skipping list reset.")
            return
        if Serverdata.PLAYER_LIST_MESSAGE_ID:
            try:
                message = await channel.fetch_message(Serverdata.PLAYER_LIST_MESSAGE_ID)
                await message.edit(content=empty_signup_message)
                return
            except disnake.NotFound:
                pass  # message was deleted; post a fresh one below
        message = await channel.send(empty_signup_message)
        await log(self.bot, f"Posted a new player list message ({message.id}). "
                            f"Set PLAYER_LIST_MESSAGE_ID to this in serverdata.")

    async def _delete_player_channels(self) -> None:
        category = self.bot.get_channel(CategoryIDs.player_channels.value)
        if category is None:
            await log(self.bot, "Player channel category not found — skipping channel cleanup.")
            return
        for channel in list(category.channels):
            try:
                await channel.delete()
            except disnake.HTTPException as e:
                await log(self.bot, f"Couldn't delete #{channel.name}: {e}")

    async def open_signups(self, *, wipe: bool) -> None:
        """Put the bot into the signup phase. wipe=True clears the roster first."""
        session = self.bot.session
        if wipe:
            session.players.clear()
            delete_players()
            if Serverdata.create_playerchannels and Serverdata.reset_channels:
                await self._delete_player_channels()
            await self._reset_player_list_message()

        session.state = GamePhase.SIGNUPS
        await update_player_list(self.bot)
        await self._set_presence()

    # --- commands -----------------------------------------------------

    @commands.command(name="signup")
    async def signup(self, ctx: commands.Context, identifier: str = "", nickname: str = "") -> None:

        session = self.bot.session
        guild = self.bot.get_guild(Serverdata.SERVER_ID)

        # already in?
        if any(p.DISCORD_ID == ctx.author.id for p in session.players.values()):
            await ctx.reply("You're already signed up!")
            return

        identifier = "".join(c for c in identifier.lower().strip() if c in VALID_CHARS)

        if not 3 <= len(identifier) <= 6:
            await ctx.reply(
                "To sign up, pick a code of 3-6 characters from `0-9` or `a-z`, "
                "e.g. `7a4`. Use `>signup 7a4` to get the Town role!"
            )
            return

        if identifier in session.players:
            await ctx.reply("That code is already taken!")
            return

        if len(session.players) >= Serverdata.num_players:
            await ctx.reply("Signups are full!")
            return

        nickname = nickname.strip() or ctx.author.display_name

        # create the private player channel
        channel_id = 0
        if Serverdata.create_playerchannels:
            category = self.bot.get_channel(CategoryIDs.player_channels.value)
            if category is None:
                await ctx.reply("Couldn't find the player-channel category — tell an admin.")
                return

            overwrite = disnake.PermissionOverwrite(
                view_channel=True, send_messages=True,
                send_messages_in_threads=True, create_public_threads=True,
                manage_messages=True,
            )
            channel = await guild.create_text_channel(
                name=f"{identifier}-{nickname}",
                category=category,
                topic="Your private player channel: role info, actions, and questions go here.",
                overwrites={guild.get_member(ctx.author.id): overwrite},
            )
            channel_id = channel.id

        # record the player
        player = Player(
            identifier=identifier,
            nickname=nickname,
            discord_id=ctx.author.id,
            bound_channel=channel_id,
            alive=True,
            rolename="N/A",
            notes="",
            log="Log",
        )
        save_player_to_database(player)
        session.players[identifier] = player

        member = guild.get_member(ctx.author.id)
        if member is not None:
            await member.add_roles(guild.get_role(RoleIDs.alive.value))

        await update_player_list(self.bot)
        await self._set_presence()

        await ctx.reply(
            f"Congratulations on signing up, <@{ctx.author.id}>! You've been given the "
            f"Town Member role and added to <#{ChannelIDs.player_list.value}>."
        )
        await log(self.bot, f"Added player `{identifier}` ({nickname}).")

    @commands.command(name="remove")
    @commands.has_permissions(administrator=True)
    async def remove(self, ctx, identifier: str = ""):
        player = self.bot.session.players.pop(identifier, None)
        if player is None:
            await ctx.reply(f"No player `{identifier}`.")
            return
        del_player(identifier)
        await update_player_list(self.bot)
        await self._set_presence()
        await ctx.reply(f"Removed `{identifier}`.")

    @commands.command(name="resume_signups")
    @commands.has_permissions(administrator=True)
    async def resume_signups(self, ctx: commands.Context) -> None:
        """Reopen signups and restore the roster after a crash."""

        session = self.bot.session

        if session.players:
            await ctx.reply(
                f"Session already holds {len(session.players)} players — "
                "nothing to recover. Use `>reset_signups confirm` to start over."
            )
            return

        if not load_players_from_database(session, 0):
            await ctx.reply("No pre-game roster found in the database.")
            return

        await self.open_signups(wipe=False)
        await ctx.reply(f"Signups reopened with {len(session.players)} players restored.")
        await log(self.bot, f"Signups resumed by {ctx.author} — {len(session.players)} players.")

    @commands.command(name="reset_signups")
    @commands.has_permissions(administrator=True)
    async def reset_signups(self, ctx: commands.Context, confirm: str = "") -> None:
        if confirm != "confirm":
            await ctx.reply("This clears the roster and all pre-game data. Run `>reset_signups confirm`.")
            return
        await self.open_signups(wipe=True)
        await ctx.reply("Signups reset and open.")
        await log(self.bot, f"Signups reset by {ctx.author}.")


def setup(bot: commands.Bot) -> None:
    bot.add_cog(Signups(bot))