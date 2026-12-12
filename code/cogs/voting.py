# cogs/gameplay.py
import disnake
from disnake.ext import commands, tasks

from core.state import GamePhase
from core.utils import get_player, update_player_list, log
from core.db import record_vote, check_vote, count_votes, clear_votes, remove_recorded_vote, find_nonvoters, get_votes
from core.serverdata import ChannelIDs, CategoryIDs, Serverdata, help_command_text_global, help_command_text_hackers, help_command_text_me
from game.phases import reminder, night_end, phasechange


class Voting(commands.Cog):
    """Player commands, available only during an active game."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # --- helpers ------------------------------------------------------

    def _check(self, user) -> bool:
        session = self.bot.session

        if user.guild_permissions.administrator:
            return True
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
    

    # command to vote during the day
    @commands.command(name="vote")
    async def vote(self, ctx: commands.Context, *targets):

        phase = self.bot.session.current_phase

        # only player channel voting is allowed
        if ctx.channel.category.id != CategoryIDs.player_channels.value:
            await ctx.send("You can only vote in your player channel!")
            return
    
        # submitter is the player whose channel we're in, error stores what went wrong
        error: str = ""
        submitter: str = get_player(self.bot.session, ctx.channel.id).IDENTIFIER

        # if we're trying to see the action
        if targets[0] in ("view", "plan"):
            previous_action = check_vote(submitter, phase)
            await ctx.send("You haven't yet submitted a vote this phase!" if previous_action is None
                       else f"Your submitted vote: <@{get_player(self.bot.session, previous_action['target']).DISCORD_ID}>")
            return
    
        # depending on what they provided as arguments, log an appropriate error / record the vote
        match targets:

            case _ if not get_player(self.bot.session, submitter).ALIVE:                      # you have to be alive to vote
                error = f"You can't vote after you've died!"

            case []:                                                        # you have to provide an argument
                error = f"You need to provide a player to vote for!"

            case _ if not phase % 2:                                # phase must be 1 mod 2 (day)
                error = f"You can only vote during day phases!"
            
            case _ if phase == 1:                                   # but not 1 exactly (day 0)
                error = f"There's no lynch on Day 1!"

            case [_, *extra] if extra:                                      # can't provide multiple arguments
                error = f"You can only vote for 1 player, but you voted for {len(extra) + 1}!"

            case ["nobody"]:                                                # voting for "nobody": confirm, log, record
                await ctx.send(f"Successfully voted for nobody!")
                await log(self.bot, f"{submitter} voted for nobody")
                record_vote(phase, submitter, "nobody")
                return

            case ["abstain"]:                                               # voting for "nobody": confirm, log, record
                await ctx.send(f"Successfully removed your vote!")
                await log(self.bot, f"{submitter} voted for abstain")
                record_vote(phase, submitter, "abstain")
                return

            case [identifier] if (target := get_player(self.bot.session, identifier)) is None:    # voting for an invalid target
                error = f"No player by that identifier was found - please use a code from #ship-manifest or a Discord ID, or use 'nobody' / 'abstain'."

            case _ if not target.ALIVE:                                     # can't vote for a dead player 
                error = f"You can't vote for a dead player!"

        # if there's an error, log it and quit
        if error:
            await ctx.send(error)
            return

        # records the vote in the database
        record_vote(phase, submitter, target.IDENTIFIER)
    
        # if successful, log the vote and confirm it to the player
        await ctx.send(f"Successfully voted for <@{target.DISCORD_ID}>!")
        await log(self.bot, f"{submitter} voted for {target.IDENTIFIER}")


    # allows us to view all actions
    @commands.command(name="view_votes")
    @commands.has_permissions(administrator=True)
    async def view_actions_command(self, ctx: commands.Context, phase: int = -1):

        # default value is -1, use CURRENT_PHASE value if so
        if phase == -1: phase = self.bot.session.current_phase

        # gets all actions fulfilling this
        all_votes = get_votes(phase)

        await ctx.send("All votes:\n" + "\n".join([f"`{x['submitter']}` voted for `{x['target']}`" for x in all_votes]))
        counted_votes = count_votes(self.bot.session, phase)
        await ctx.send("Vote Count:\n" + "\n".join([f"'{get_player(self.bot.session, x).NICKNAME}' was voted {counted_votes[x]} times" for x in counted_votes]))


    @commands.command(name="remove_vote")
    @commands.has_permissions(administrator=True)
    async def remove_vote(self, ctx: commands.Context, target):
        remove_recorded_vote(target, self.bot.session.current_phase)
        await ctx.reply(f"removed vote of {target}")

    @commands.command(name="manual_clear_votes")
    @commands.has_permissions(administrator=True)
    async def manual_clear_votes(self, ctx: commands.Context):
        clear_votes()

    @commands.command(name="publish_vote_count")
    @commands.has_permissions(administrator=True)
    async def publish_vote_count(self, ctx: commands.Context, public):
        if public == "True":
            channel = self.bot.get_channel(ChannelIDs.announcements.value)
        else:
            channel = self.bot.get_channel(ChannelIDs.log.value)
        counted_votes = count_votes(self.bot.session, self.bot.session.current_phase)
        await channel.send("Vote Count Update:\n" + "\n".join([f"{x} was voted by {counted_votes[x]} player(s)" for x in counted_votes]))
        nonvoters = find_nonvoters(self.bot.session, self.bot.session.current_phase)
        await channel.send("Nonvoters:\n" + ", ".join(nonvoters))
def setup(bot: commands.Bot) -> None:
    bot.add_cog(Voting(bot))