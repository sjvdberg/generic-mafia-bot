# cogs/gameplay.py
import disnake
from disnake.ext import commands, tasks

from core.state import GamePhase, TimeOfDay
from core.utils import get_player, update_player_list, log
from core.serverdata import ChannelIDs, CategoryIDs, Serverdata


class GameSpecific(commands.Cog):
    """Player commands, available only during an active game."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # --- helpers ------------------------------------------------------

    def _check(self, user) -> bool:
        session = self.bot.session

        if session.state is not GamePhase.IN_GAME:
            raise commands.CheckFailure("There's no game running right now.")

        return True

    def player_of(self, ctx_or_inter):
        """The Player object for whoever invoked the command."""
        return get_player(self.bot.session, ctx_or_inter.author.id)

    # --- gates --------------------------------------------------------

    async def cog_check(self, ctx: commands.Context) -> bool:
        return self._check(ctx.author)

    async def cog_slash_command_check(
        self, inter: disnake.ApplicationCommandInteraction
    ) -> bool:
        return self._check(inter.author)

    # --- commands -------------------------------
    

    @commands.command(name="reveal")
    async def display_help_command(self, ctx: commands.Context):
        if not ctx.channel.category_id in (CategoryIDs.player_channels.value, CategoryIDs.host.value):
            return
        if ctx.author.guild_permissions.administrator or (self.player_of(ctx).ROLENAME == "the prince"):
            if self.bot.session.time == TimeOfDay.NIGHT:
                await ctx.reply(f"You can only reveal during the day.")
                return
            await self.bot.get_channel(ChannelIDs.announcements.value).send("- **Burnish** has revealed themselves as the **Town** *The Prince*")


def setup(bot: commands.Bot) -> None:
    bot.add_cog(GameSpecific(bot))