import disnake
from disnake.ext import commands
from core.state import GamePhase, GameSession
from core.serverdata import Serverdata, RoleIDs, ChannelIDs
from core.db import save_players_to_database, load_players_from_database, delete_player_data
from core.utils import log, set_permissions, update_player_list, get_player
from game.player import Player


class Admin(commands.Cog):
    """Commands available in every phase, restricted to server administrators."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # --- gate every command in this cog -------------------------------

    @staticmethod
    def _is_admin(user) -> bool:
        return getattr(user.guild_permissions, "administrator", False)

    async def cog_check(self, ctx: commands.Context) -> bool:
        if not self._is_admin(ctx.author):
            raise commands.MissingPermissions(["administrator"])
        return True

    async def cog_slash_command_check(
        self, inter: disnake.ApplicationCommandInteraction
    ) -> bool:
        if not self._is_admin(inter.author):
            raise commands.MissingPermissions(["administrator"])
        return True

    # --- commands -----------------------------------------------------

    # repeats after you in case you want a message somewhere
    @commands.command(name="say")
    async def say(self, ctx: commands.Context, *text):
        if not text: return
        await ctx.send(" ".join(text))


    # exports player data from current state
    @commands.command(name="export")
    async def export_player_data(self, ctx: commands.Context):
        timestamp = save_players_to_database(self.bot.session)
        await ctx.reply(f"Saved player data state with timestamp {timestamp}.")

    # imports player data from a specified timestamp provided
    @commands.command(name="import")
    async def import_player_data(self, ctx: commands.Context, timestamp: int):
        load_players_from_database(self.bot.session, timestamp)
        await update_player_list(self.bot)
        await ctx.reply(f"Loaded players from database with timestamp {timestamp}.")

    # wipes all player data
    @commands.command(name="deleteall")
    async def remove_players(self, ctx: commands.Context):
        # deletes every record in the databas
        delete_player_data()
        await ctx.reply(f"Deleted all data in the database!")


    # allows us to change any player data
    @commands.command(name="change_data")
    async def change_player_data(self, ctx: commands.Context, target: str, prop: int, *data):

        ATTRS = ("IDENTIFIER", "NICKNAME", "DISCORD_ID", "BOUND_CHANNEL",
                 "ALIVE", "ROLENAME", "NOTES", "LOG")

        if not 0 <= prop < len(ATTRS):
            await ctx.reply(f"prop must be between 0 and {len(ATTRS) - 1}.")
            return

        player = get_player(self.bot.session, target)
        if player is None:
            await ctx.reply(f"No player matching `{target}`.")
            return

        raw = " ".join(data)
        attribute = ATTRS[prop]

        # convert to the right type for this attribute
        if attribute in ("DISCORD_ID", "BOUND_CHANNEL"):
            try:
                value = int(raw)
            except ValueError:
                await ctx.reply(f"`{raw}` isn't a valid ID.")
                return
        elif attribute == "ALIVE":
            value = raw.strip().lower() in ("true", "1", "yes", "alive")
        else:
            value = raw

        old_identifier = player.IDENTIFIER
        
        if attribute == "IDENTIFIER":
            if value in self.bot.session.players:
                await ctx.reply(f"`{value}` is already taken.")
                return
            setattr(player, attribute, value)
            self.bot.session.players.pop(old_identifier, None)
            self.bot.session.players[value] = player
        else:
            setattr(player, attribute, value)

        await update_player_list(self.bot)
        await ctx.reply(f"Set `{old_identifier}`.{attribute} = `{value}`.")

    # allows us to view a player
    @commands.command(name="view_player")
    async def view_player_command(self, ctx: commands.Context, playerid : str):

        player = get_player(self.bot.session, playerid)
        if player is None:
            await ctx.reply(f"No player matching `{playerid}`.")
            return
        await ctx.reply(f"player data: {player.to_dict()}")

    # allows us to view global game data
    @commands.command(name="view_global")
    async def view_global_command(self, ctx: commands.Context):
        phase = self.bot.session.current_phase
        text = f"bot state: {self.bot.session}"
        for i in range(0, len(text), 2000):
            await ctx.reply(text[i:i + 2000])
        await ctx.reply(    f"All current data for the ongoing game (on autoplay: {Serverdata.use_loop}):\n"
            f"Phase {phase} ({GameSession.get_phase_identifier(self.bot.session)})\n"
            f"Wiretaps: {self.bot.session.wiretaps}"
        )
        await ctx.reply("Private Channels:\n" + "\n".join([f"{', '.join([f'`{participant.IDENTIFIER if isinstance(participant, Player) else participant}`' 
                                                                         for participant in self.bot.session.private_channels[channel_id][1]])}" 
                                                                         for channel_id in self.bot.session.private_channels]))



    @commands.command(name="startsignups")
    async def start_signups(self, ctx: commands.Context) -> None:
        """Open signups."""
        signups = self.bot.get_cog("Signups")
        if signups is None:
            await ctx.reply("The signups cog isn't loaded — run `>cog load signups` first.")
            return

        # players loaded from the database at startup would otherwise block new
        # signups ("already signed up", "code taken", "signups are full")
        leftover = len(self.bot.session.players)
        if leftover:
            await ctx.reply(
                f"{leftover} players from a previous session are still loaded. "
                "Run `>reset_signups confirm` to clear them and open fresh signups, "
                "or `>set_botstate SIGNUPS` to open signups keeping them."
            )
            return

        await signups.open_signups(wipe=True)
        await ctx.send("Signups are now open.")

    @commands.command(name="phase")
    async def show_phase(self, ctx: commands.Context) -> None:
        """Report the current phase."""
        s = self.bot.session
        await ctx.send(
            f"Phase: **{s.state.name}** — "
            f"{s.get_phase_identifier(s.current_phase)} "
            f"({len(s.players)} players)"
        )

    @commands.command(name="advance")
    async def advance(self, ctx: commands.Context) -> None:
        """Move to the next day/night."""
        s = self.bot.session
        if s.state is not GamePhase.IN_GAME:
            await ctx.send("Not in a game.")
            return
        s.advance()
        await ctx.send(f"Now {s.get_phase_identifier(s.current_phase)}.")


    @commands.command(name="remove_jail_wiretap")
    async def remove_jail_wiretap(self, ctx: commands.Context):
        await ctx.reply(f"Removing jail wiretap")

    @commands.command(name="reset_wiretaps")
    async def reset_wiretaps(self, ctx: commands.Context):
        self.bot.session.wiretaps = []
        await ctx.reply(f"Cleared Wiretaps")

    @commands.command(name="set_phase")
    async def set_phase(self, ctx: commands.Context, phase : int):

        self.bot.session.current_phase = phase
        if  phase % 2:
        # day phase!
            # unlock all channels that can be unlocked
            await set_permissions(self.bot, role=RoleIDs.alive.value, channel=ChannelIDs.public_chat.value, unlocked=True)
            await set_permissions(self.bot, role=RoleIDs.alive.value, channel=ChannelIDs.important_info.value, unlocked=True)
        await ctx.reply(f"Set phase to {phase}")

    @commands.command(name="set_botstate")
    async def set_botstate(self, ctx: commands.Context, state : str):

        try:
            state = GamePhase[state.upper()]
        except KeyError:
            await ctx.reply(f"Unknown state. Options: {', '.join(p.name for p in GamePhase)}")
            return
        self.bot.session.state = state
        await ctx.reply(f"set bot state to {self.bot.session.state}")

    
    @commands.command(name="add_emm_to_priv_channels")
    async def add_user_to_priv_channels(self, ctx: commands.Context, user: str):

        target = get_player(self.bot.session, user)
        if target is None:
            await ctx.reply(f"No player matching `{user}`.")
            return
        user_id = target.DISCORD_ID
        user = target.IDENTIFIER

        guild = self.bot.get_guild(Serverdata.SERVER_ID)
        member = guild.get_member(user_id)
        for channel_id in self.bot.session.private_channels:
            for player in self.bot.session.private_channels[channel_id][1]:
                identifier = player.IDENTIFIER if isinstance(player, Player) else player
                if identifier == user:
                    await guild.get_channel(channel_id).set_permissions(
                        member, overwrite=disnake.PermissionOverwrite(view_channel=True)
                    )
                    await ctx.send(f"Added {user} to <#{channel_id}>")

    


    
def setup(bot: commands.Bot) -> None:
    bot.add_cog(Admin(bot))