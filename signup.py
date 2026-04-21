from disnake.ext import commands
import disnake
from serverdata import *
from random import randint
import pymongo
from datetime import datetime
from  wiretap import *
from player import *
from serverdata import Serverdata

# all intents, help command gone to remove spoilers
bot: commands.Bot = commands.Bot(">", intents=disnake.Intents.all(), help_command=None)



# to connect to the database
database_client_connection = pymongo.MongoClient(Serverdata.database_connection)["everything"]
database_players = database_client_connection["players"]

@bot.command(name="help")
async def help(ctx: commands.Context, *args):
    await ctx.reply("This command will become available when the game actually starts!")


empty_signup_message = f"""# List of All Players

**Players Signed Up**: 0/{Serverdata.num_players}
​"""

@bot.command(name="signup")
async def signup(ctx: commands.Context, identifier = "", nickname = ""):
    global guild

    message = await guild.get_channel(ChannelIDs.player_list.value).fetch_message(Serverdata.PLAYER_LIST_MESSAGE_ID)
    playerlist = message.content.split("\n\n")[1].split("\n")

    identifier = "".join([i for i in identifier.lower().strip() if i in "0123456789abcdefghijklmnopqrstuvwxyz"])

    if str(ctx.author.id) in "".join(playerlist):
        await ctx.reply("You're already signed up!")
        return 
    if len(identifier) > 6 | len(identifier) < 3:
        await ctx.reply("To sign up, you must pick a code. This can be 3-6 characters from 0-9 or a letter eg. `7a4`. Use `>signup 7a4` with your code to get the Main deck role!")
        return

    try: x = int(identifier, 36)
    except:
        await ctx.reply("This doesn't seem to be a valid code. Remember, you need three characters in `0123456789abcdef`.")
        return
    
    if f"`{identifier}`" in "".join(playerlist):
        await ctx.reply("That code is already taken!")
        return
    
    playerlist.append(f"`{identifier}` - <@{ctx.author.id}>")
    newtext = "\n".join(playerlist)
    
    content = f"# List of All Players\n\n{newtext}\n\n**Players Signed Up**: {newtext.count('` - ')}/{Serverdata.num_players}\n​"
    
    await ctx.reply(f"Congratulations on signing up, <@{ctx.author.id}>! You've been given the Townsfolk role, and added to <#{ChannelIDs.player_list.value}>.")

    member = guild.get_member(ctx.author.id)
    await member.add_roles(guild.get_role(RoleIDs.alive.value))

    await message.edit(content=content)
    await bot.change_presence(activity=disnake.Game(name=f"{newtext.count('` - ')} Signups!"))

    if Serverdata.create_playerchannels:
        category = bot.get_channel(CategoryIDs.player_channels.value)

        # overwrite for the player channel
        ovw_view = disnake.PermissionOverwrite(view_channel=True, send_messages=True, send_messages_in_threads=True, create_public_threads=True, manage_messages=True)

        # make a private player channel that only they can see
        channel = await guild.create_text_channel(name=f"{identifier}-{nickname}", category=category,
                                        topic=f"This is your private player channel, where information about your role, actions, and such goes. You can also ask questions here, as well as using various commands.",
                                        overwrites={guild.get_member(ctx.author.id): ovw_view})
        
        # make a player string for them
        player_string = f"{identifier} | {nickname} | {ctx.author.id} | {channel.id} | True | N/A |  | Log"
        save_player_to_database(Player(player_string))
        channel =  database_players.find_one({"identifier" : "b4c", "discord_id" : ctx.author.id})["bound_channel"]
        log = await bot.fetch_channel(ChannelIDs.log.value)
        await log.send(f'added player {nickname}')

    

@bot.command(name="remove")
@commands.has_permissions(administrator=True)
async def remove(ctx: commands.Context, identifier = ""):
    database_players.delete_one(
        {'identifier' : identifier}
        )


# when the bot starts up, it's time to remake player channels
@bot.event
async def on_ready():

    global guild
    guild = bot.guilds[0]
    if(Serverdata.PLAYER_LIST_MESSAGE_ID != 0):
        message = await guild.get_channel(ChannelIDs.player_list.value).fetch_message(Serverdata.PLAYER_LIST_MESSAGE_ID)
        playercount = message.content.split()[-2]
    else:
        message = await bot.get_channel(ChannelIDs.player_list.value).send(empty_signup_message)
        playercount = 0
    if Serverdata.reset_channels:
        await message.edit(content=empty_signup_message)
    
    if Serverdata.create_playerchannels and Serverdata.reset_channels:
        database_players.drop()
        category = bot.get_channel(CategoryIDs.player_channels.value) 
        channels = category.channels
    
        # deletes them in turn
        for channel in channels:
            try: await channel.delete() 
            except AttributeError: pass
        

    await bot.change_presence(activity=disnake.Game(name=f"{playercount} Signups!"))
    
# reads in player data from the database
def save_player_to_database(player) -> int:

    # a UNIX timestamp as an integer - this is returned
    timestamp = 0

    # for each player, insert 
    database_players.insert_one(
        {
            "identifier": player.IDENTIFIER,
            "nickname": player.NICKNAME,
            "discord_id": player.DISCORD_ID,
            "bound_channel": player.BOUND_CHANNEL,
            "alive": player.ALIVE,
            "rolename": player.ROLENAME,
            "notes": player.NOTES.replace("no notes yet", ""),
            "log": player.LOG,
            "timestamp": timestamp
        }
    )

    database_players.update_one(
        {"latest": True},
        {"$set": {"time": timestamp}}
        )

bot.run(Serverdata.bot_id)
