# cogs/gameplay.py
import disnake
from disnake.ext import commands, tasks

from core.state import GamePhase
from core.utils import get_player, update_player_list, log
from core.db import record_vote, check_vote
from core.serverdata import ChannelIDs, CategoryIDs, Serverdata, help_command_text_global, help_command_text_hackers, help_command_text_me
from game.phases import process_tasks, handle_deaths, distribute_messages, reminder, phasechange, night_end


class Whispers(commands.Cog):
    """Player commands, available only during an active game."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.loop_reminder.start()
        self.loop_night_end.start()
        self.loop_phasechange.start()

    def cog_unload(self) -> None:
        self.loop_reminder.cancel()
        self.loop_night_end.cancel()
        self.loop_phasechange.cancel()

    # --- helpers ------------------------------------------------------

    def _check(self, user) -> bool:
        session = self.bot.session

        if session.state is not GamePhase.IN_GAME:
            raise commands.CheckFailure("There's no game running right now.")

        player = get_player(session, user.id)
        if player is None:
            raise commands.CheckFailure("You're not in this game.")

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
    

def setup(bot: commands.Bot) -> None:
    bot.add_cog(Whispers(bot))