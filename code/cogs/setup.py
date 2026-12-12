# cogs/setup.py
import disnake
from disnake.ext import commands

from core.state import GamePhase
from core.serverdata import Serverdata, ChannelIDs, CategoryIDs, RoleIDs
from core.utils import log, update_player_list
from core.db import save_players_to_database, database_players
from game.gamedata_loader import load_gamedata
from game.player import Player


class Setup(commands.Cog):
    """Builds the game: channels, roles, and the initial player list."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def cog_check(self, ctx: commands.Context) -> bool:
        if not ctx.author.guild_permissions.administrator:
            raise commands.MissingPermissions(["administrator"])
        if self.bot.session.state is not GamePhase.SETUP:
            raise commands.CheckFailure("Not in the setup phase.")
        return True

    # --- helpers ------------------------------------------------------

    def _existing_channel(self, identifier: str, discord_id: int) -> int:
        doc = database_players.find_one(
            {"identifier": identifier, "discord_id": discord_id}
        )
        return doc["bound_channel"] if doc else 0

    async def _build_player(self, guild, category, ovw, line: str) -> Player | None:
        parts = [p.strip() for p in line.split("|", 3)]
        if len(parts) != 4:
            await log(self.bot, f"Setup: malformed line `{line}` — expected 4 fields.")
            return None
        identifier, nickname, discord_id, rolename = parts
        try:
            discord_id = int(discord_id)
        except ValueError:
            await log(self.bot, f"Setup: bad discord id in `{line}`.")
            return None

        member = guild.get_member(discord_id)
        if member is None:
            await log(self.bot, f"Setup: no member for `{identifier}` ({discord_id}).")
            return None

        await member.add_roles(guild.get_role(RoleIDs.alive.value))
        await member.remove_roles(guild.get_role(RoleIDs.dead.value))

        if Serverdata.reset_channels:
            channel = await guild.create_text_channel(
                name=f"{identifier}-{nickname}",
                category=category,
                topic="Your private player channel: role info, actions, and questions go here.",
                overwrites={member: ovw},
            )
            channel_id = channel.id
        else:
            channel_id = self._existing_channel(identifier, discord_id)
            if not channel_id:
                await log(self.bot, f"Setup: no stored channel for `{identifier}`.")
                return None

        return Player(
            identifier=identifier,
            nickname=nickname,
            discord_id=discord_id,
            bound_channel=channel_id,
            alive=True,
            rolename=rolename,
            notes="",
            log="Log",
        )

    async def _apply_permissions(self, guild, player: Player) -> None:
        channel = self.bot.get_channel(player.BOUND_CHANNEL)
        if channel is None:
            await log(self.bot, f"Setup: channel {player.BOUND_CHANNEL} not found.")
            return

        await channel.set_permissions(
            target=guild.get_role(RoleIDs.spectator.value),
            overwrite=disnake.PermissionOverwrite(view_channel=True),
        )

        member = guild.get_member(player.DISCORD_ID)
        mafia_category = self.bot.get_channel(ChannelIDs.mafia_chat.value).category
        alignment_by_role = load_gamedata()[0]
        is_mafia = alignment_by_role.get(player.ROLENAME.lower(), 0) == 1
        await mafia_category.set_permissions(target=member, view_channel=is_mafia)

    # --- commands -----------------------------------------------------

    @commands.command(name="build_game")
    async def build_game(self, ctx: commands.Context, confirm: str = "") -> None:
        """Create player channels, assign roles, and populate the session."""

        session = self.bot.session
        guild = self.bot.get_guild(Serverdata.SERVER_ID)

        if session.players and confirm != "confirm":
            await ctx.reply(
                f"Session holds {len(session.players)} players. "
                "Run `>build_game confirm` to rebuild anyway."
            )
            return

        await self.bot.change_presence(activity=disnake.Game(name="Setting Up Game"))
        playerdata = load_gamedata()[1]
        await ctx.reply(f"Building game for {len(playerdata)} players…")

        category = self.bot.get_channel(CategoryIDs.player_channels.value)
        if category is None:
            await ctx.reply("Player-channel category not found.")
            return


        ovw = disnake.PermissionOverwrite(
            view_channel=True, send_messages=True, send_messages_in_threads=True,
            create_public_threads=True, manage_messages=True,
        )

        built = []
        for line in playerdata:
            try:
                player = await self._build_player(guild, category, ovw, line)
            except Exception as e:
                await log(self.bot, f"Setup failed on `{line}`: {e}")
                continue
            if player is not None:
                built.append(player)

        for player in built:
            await self._apply_permissions(guild, player)

        session.players = {p.IDENTIFIER: p for p in built}
        session.current_phase = 0

        await update_player_list(self.bot)
        save_players_to_database(session)

        await ctx.reply(f"Setup complete: {len(built)} players built.")
        await log(self.bot, f"Game built with {len(built)} players.")

    @commands.command(name="start_game")
    async def start_game(self, ctx: commands.Context) -> None:
        """Move from SETUP into the game proper."""
        if not self.bot.session.players:
            await ctx.reply("No players — run `>build_game` first.")
            return
        self.bot.session.state = GamePhase.IN_GAME
        save_players_to_database(self.bot.session)
        await ctx.reply("Game started.")


def setup(bot: commands.Bot) -> None:
    bot.add_cog(Setup(bot))