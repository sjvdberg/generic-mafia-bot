# cogs/gameplay.py
import disnake
from disnake.ext import commands, tasks

from core.state import GamePhase
from core.utils import get_player, update_player_list, log
from core.db import record_vote, check_vote
from core.serverdata import ChannelIDs, CategoryIDs, Serverdata, help_command_text_global, help_command_text_hackers, help_command_text_me
from game.phases import process_tasks, handle_deaths, distribute_messages, reminder, phasechange, night_end


class Gameplay(commands.Cog):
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

    # --- loops ----------------------------------

    @tasks.loop(time=Serverdata.times_reminder)
    async def loop_reminder(self) -> None:
        if self.bot.session.state is not GamePhase.IN_GAME:
            return
        if Serverdata.use_loop:
            await reminder(self.bot)
        else:
            await log(self.bot, "Reminder time, but looping is off — use `>manual_reminder`.")

    @tasks.loop(time=Serverdata.times_phasechange_start)
    async def loop_night_end(self) -> None:
        if self.bot.session.state is not GamePhase.IN_GAME:
            return
        if Serverdata.use_loop and self.bot.session.state:
            await night_end(self.bot, False)

    @tasks.loop(time=Serverdata.times_phasechange_end)
    async def loop_phasechange(self) -> None:
        if self.bot.session.state is not GamePhase.IN_GAME:
            return
        if Serverdata.use_loop and Serverdata.end_phase_on_loop:
            await phasechange(self.bot, False)

    async def before_loops(self) -> None:
        await self.bot.wait_until_ready()

    loop_reminder.before_loop(before_loops)
    loop_night_end.before_loop(before_loops)
    loop_phasechange.before_loop(before_loops)

    # --- commands -------------------------------
    

    @commands.command(name="help")
    async def display_help_command(self, ctx: commands.Context):

        if ctx.channel.category_id in (CategoryIDs.player_channels.value, CategoryIDs.mafia.value):
            await ctx.send(help_command_text_global)
        if ctx.channel.category_id == CategoryIDs.mafia.value:
            await ctx.send(help_command_text_hackers)
        if ctx.author.guild_permissions.administrator:
            await ctx.send(help_command_text_me)

    # manually runs distribute_messages
    @commands.command(name="manual_distribute_messages")
    @commands.has_permissions(administrator=True)
    async def manual_distribute_messages(self, ctx: commands.Context):
        await log(self.bot, f"Distributing messages based on manual trigger")
        await distribute_messages(self.bot)

    # manually runs handle_deaths
    @commands.command(name="manual_handle_deaths")
    @commands.has_permissions(administrator=True)
    async def manual_handle_deaths(self, ctx: commands.Context):
        await log(self.bot, f"Handling deaths  based on manual trigger")
        await handle_deaths(self.bot)
        
    # manually runs process tasks
    @commands.command(name="manual_process_tasks")
    @commands.has_permissions(administrator=True)
    async def manual_process_tasks(self, ctx: commands.Context):
        await log(self.bot, f"Completing tasks based on manual trigger")
        await process_tasks(self.bot)

    #allows each of the three to be run manually whenever
    @commands.command(name="manual_reminder")
    @commands.has_permissions(administrator=True)
    async def manual_helper_reminder(self, ctx: commands.Context): await reminder(self.bot)
    
    @commands.command(name="manual_night_end")
    @commands.has_permissions(administrator=True)
    async def manual_helper_night_end(self, ctx: commands.Context): await night_end(self.bot, False )
    
    @commands.command(name="manual_phasechange")
    @commands.has_permissions(administrator=True)
    async def manual_helper_phasechange(self, ctx: commands.Context): await phasechange(self.bot, False)

    @commands.command(name="toggleloop")
    @commands.has_permissions(administrator=True)
    async def toggle_running_game_on_loop(self, ctx: commands.Context):

        # flips the value and confirms in chat
        Serverdata.use_loop = not Serverdata.use_loop
        await ctx.reply(f"Set automatic looping to {Serverdata.use_loop}.")   


def setup(bot: commands.Bot) -> None:
    bot.add_cog(Gameplay(bot))