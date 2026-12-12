from dotenv import load_dotenv
load_dotenv()
from disnake.ext import commands, tasks
import disnake
import os
from core.serverdata import *
from game.player import Player
from core.state import GameSession, GamePhase
from core.db import save_players_to_database, load_players_from_database
from core.utils import set_permissions, log, update_player_list, category_filter, handle_redirects


class GameBot(commands.Bot):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session = GameSession()



bot = GameBot(">", intents=disnake.Intents.all(), help_command=None)

for name in Serverdata.enabled_cogs:
    try:
        bot.load_extension(f"cogs.{name}")
    except Exception as e:
        print(f"Failed to load cogs.{name}: {e}")

_startup_done = False

@bot.event
async def on_ready():
    global _startup_done
    if _startup_done:
        return
    _startup_done = True

    await bot.change_presence(activity=disnake.Game(name="Rebooting..."))

    load_players_from_database(bot.session)

    guild = bot.get_guild(Serverdata.SERVER_ID)
    if guild is None:
        print(f"Not in guild {Serverdata.SERVER_ID}!")
        return

    # even phase = night, so talking is locked; odd = day, unlocked
    unlocked = bool(bot.session.current_phase % 2)
    await set_permissions(bot, role=RoleIDs.alive.value,
                          channel=ChannelIDs.public_chat.value, unlocked=unlocked)
    await set_permissions(bot, role=RoleIDs.alive.value,
                          channel=ChannelIDs.important_info.value, unlocked=unlocked)

    await update_player_list(bot)
    await log(bot, f"------- STARTUP FINISHED — phase {bot.session.state.name}, "
                   f"{bot.session.get_phase_identifier(bot.session.current_phase)}, "
                   f"{len(bot.session.players)} players -------")

    await bot.change_presence(activity=disnake.Game(name="Minr Mafia"))

@bot.event
async def on_guild_join(guild):
    if guild.id != Serverdata.SERVER_ID:
        await guild.leave()

# the main process which runs for every message on the server
@bot.event
async def on_message(message: disnake.Message):

    # bots and DMs first — message.guild is None in a DM
    if message.author.bot: return
    if message.guild is None: return
    if message.guild.id != Serverdata.SERVER_ID: return

    if category_filter(message, strict=False): return
    await handle_redirects(bot, message)
    if category_filter(message, strict=True): return

    await bot.process_commands(message)

# if administrator requests a shutdown, trigger it as normal
@bot.command(name="shutdown")
@commands.has_permissions(administrator=True)
async def shutdown(ctx: commands.Context):
    await ctx.reply("Disconnecting! Running quit process.")
    await bot.close()

@bot.command(name="cog")
@commands.has_permissions(administrator=True)
async def cog_control(ctx: commands.Context, action: str, name: str):
    target = f"cogs.{name}"
    try:
        match action:
            case "load":   bot.load_extension(target)
            case "unload": bot.unload_extension(target)
            case "reload": bot.reload_extension(target)
            case _:
                await ctx.reply("Use load, unload, or reload.")
                return
    except commands.ExtensionError as e:
        await ctx.reply(f"```{e}```")
        return
    await ctx.reply(f"{action}ed `{target}`.")

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.MissingPermissions):
        await ctx.reply("You need administrator permissions for that.")
    elif isinstance(error, commands.CheckFailure):
        await ctx.reply(str(error))
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.reply(f"Missing argument: `{error.param.name}`")
    else:
        await ctx.reply("Something went wrong — check the log.")
        raise error

try: 
    bot.run(os.getenv("DISCORD_TOKEN"))
# exit / shutoff code
finally:

    print("\nShutting down bot!")

    if not bot.session.players:
        print("No players in session — nothing to save.")
    else:
        try:
            timestamp = save_players_to_database(bot.session)
            print(f"Saved player data state with timestamp {timestamp}.")
        except Exception:
            import traceback
            traceback.print_exc()
            print("Save failed — original error (if any) follows.")

    print("Completed shutdown process, exiting program.")


