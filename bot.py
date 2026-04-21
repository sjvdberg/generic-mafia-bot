from disnake.ext import commands, tasks
import disnake
from time import sleep
from datetime import datetime, time, timedelta, timezone
from re import findall
import pymongo
from player import *
from serverdata import *
from gamedata import *
from wiretap import *
import shelve


# all intents because why not, and prefix > for commands
bot: commands.Bot = commands.Bot(">", intents=disnake.Intents.all(), help_command=None)
CURRENT_PHASE = 0
all_players: list[Player] = []


# scheduled task times in UTC

# database client connection with my MongoDB credentials (code version)
# objects are created to connect to the votes table
database_client_connection = pymongo.MongoClient(Serverdata.database_connection)["everything"]
database_votes = database_client_connection["votes"]
database_players = database_client_connection["players"]
database_actions = database_client_connection["actions"]

# gets a phase identifier (eg. Day 0 or N2) from a phase number - long is the difference between Day 0 and D0
def get_phase_identifier(phase: int, long: bool = True):
    if long: return ("Night ", "Day ")[phase % 2] + str((phase+1) // 2)
    return f"{'ND'[phase % 2]}{(phase+1) // 2}"



# gets a player object from any identifiable data
def get_player(data) -> Player | None:
    for player in all_players:

        if str(data).lower() in (
            str(player.IDENTIFIER),
            str(player.NICKNAME).lower(),
            str(player.DISCORD_ID),
            str(player.BOUND_CHANNEL)):
            
            return player

# logs a message
async def log(data: str):
    await bot.get_channel(ChannelIDs.log.value).send(data)

# permission overwrites for locking and unlocking channels
async def set_permissions(player: int = None, role: int = None, channel: int = None, category: bool = False, unlocked: bool | None = True) -> None:

    # the trifecta of permissions: True if we're unlocking, None to lock down
    overwrite = disnake.PermissionOverwrite(send_messages=unlocked, send_messages_in_threads=unlocked, create_public_threads=unlocked)

    # the specified role, and the channel we're looking for
    target = guild.get_role(role) if role else guild.get_member(player)
    discord_channel: disnake.TextChannel = bot.get_channel(channel)

    # set permissions for either the channel or the whole category
    if not category: await discord_channel.set_permissions(target=target, overwrite=overwrite)
    else: await discord_channel.category.set_permissions(target=target, overwrite=overwrite)

# filters the message to only categories we might need to deal with things
def category_filter(message: disnake.Message, strict: bool = False) -> bool:

    # return False if an admin is doing it just in case we need to (?)
    if message.author.guild_permissions.administrator: return False

    # first three categories have commands possible inside them, last two are only important for redirects

    # text to process, appropriately filtered
    category = message.channel.category.name.lower().strip().split()[0]
    # returns True unless we're:
    # in a category that accepts commands
    # in a category that accepts redirects and strict is set to False
    return not (category in Serverdata.command_categories or (category in Serverdata.redirect_categories and not strict))

# updates the ship manifest
async def update_manifest() -> None:

    # finds the message to edit and replaces it with the player list
    message = await guild.get_channel(ChannelIDs.player_list.value).fetch_message(Serverdata.PLAYER_LIST_MESSAGE_ID)
    playerlist = "\n".join(map(str, all_players))
    count = f"{len([i for i in all_players if i.ALIVE])}/{len(all_players)}"

    content = f"# List of All Players\n*(players struck through are dead)*\n\n{playerlist}\n\n**Living Players**: {count}\n​"
    await message.edit(content=content)

def save_players_to_database() -> int:

    # a UNIX timestamp as an integer - this is returned
    timestamp = int(datetime.now().timestamp())

    # for each player, insert all their data
    if all_players:
        database_players.insert_many([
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
            for player in all_players
        ])

    # writes the current data of the bot to a file so we can reload it on startup
    global CURRENT_PHASE, wiretaps

    with shelve.open("savedata") as db:
        db['CURRENT_PHASE'] = CURRENT_PHASE
        db['wiretaps'] = wiretaps
        db['timestamp'] = timestamp
        db['private_channels'] = private_channels

    return timestamp

# reads the player data for all players from the database at a moment in time
def load_players_from_database(timestamp: int = 0):
    global all_players, CURRENT_PHASE, wiretaps, private_channels

    # gets timestamp if none provided according to the savedata
    if not timestamp:
        with shelve.open("savedata") as db:
            CURRENT_PHASE = db['CURRENT_PHASE']
            wiretaps = db['wiretaps']
            timestamp = db['timestamp']
            private_channels = db['private_channels']


    # find all the players at the provided instant in time
    query = database_players.find({"timestamp": timestamp})
    
    # build a list of players based on the data points found in the query
    all_players = [
        Player(" | ".join((str(q[datapoint]) for datapoint in
        ("identifier", "nickname", "discord_id", "bound_channel", "alive", "rolename", "notes", "log"))))
        for q in query
    ]
    for player in all_players:
        print(player)

    # sort this list into our standard order
    all_players = sorted(all_players, key = lambda x: identifier_sorting_key(x.IDENTIFIER))

# handles all redirects - deep sea microphone, wiretap receiver, and spy.
async def handle_redirects(message: disnake.Message):
    global wiretaps

    if message.channel.category.name.lower().split()[0] not in Serverdata.redirect_categories: return

    # handle all custom wiretaps
    for wiretap in wiretaps:
        channelid : int = message.channel.id
        source : int = wiretap.source

        # anonymous vs named wiretaps
        name = wiretap.alias if wiretap.anonymous else message.author.name
        if channelid == source:
            await bot.get_channel(wiretap.destination).send(
                f"[{bot.get_channel(wiretap.source).name}] {name}: {message.content}"
            )

# repeats after you in case you want a message somewhere
@bot.command(name="say")
@commands.has_permissions(administrator=True)
async def say(ctx: commands.Context, *text):
    if not text: return
    await ctx.send(" ".join(text))

@bot.command(name="add_emm_to_priv_channels")
@commands.has_permissions(administrator=True)
async def add_user_to_priv_channels(ctx: commands.Context, user: str):

    user_id = get_player(user).DISCORD_ID
    user = get_player(user).IDENTIFIER

    for channel_id in private_channels:
        for player in private_channels[channel_id][1]:
            identifier = player.IDENTIFIER if isinstance(player, Player) else player
            if identifier == user:
                await guild.get_channel(channel_id).set_permissions(target=guild.get_member(user_id), overwrite=disnake.PermissionOverwrite(view_channel=True))
                await ctx.send(f"Added {user} to <#{channel_id}>")


# exports player data from current state
@bot.command(name="export")
@commands.has_permissions(administrator=True)
async def export_player_data(ctx: commands.Context):

    timestamp = save_players_to_database()
    await ctx.reply(f"Saved player data state with timestamp {timestamp}.")

# imports player data from a specified timestamp provided
@bot.command(name="import")
@commands.has_permissions(administrator=True)
async def import_player_data(ctx: commands.Context, timestamp: int):

    load_players_from_database(timestamp)
    await update_manifest()
    await ctx.reply(f"Loaded players from database with timestamp {timestamp}.")

# wipes all player data
@bot.command(name="deleteall")
@commands.has_permissions(administrator=True)
async def delete_player_data(ctx: commands.Context):

    # deletes every record in the database
    database_players.delete_many({})
    database_votes.delete_many({})
    database_actions.delete_many({})
    await ctx.reply(f"Deleted all data in the database!")


# allows us to change any player data
@bot.command(name="change_data")
@commands.has_permissions(administrator=True)
async def change_player_data(ctx: commands.Context, target: str, prop: int, *data):

    # gets the name of the attribute and what we're putting in it
    data = " ".join(data)
    attribute = "IDENTIFIER NICKNAME DISCORD_ID BOUND_CHANNEL ALIVE ROLENAME NOTES LOG".split()[prop]
    await ctx.reply(f"assigning {data} to {target} property {prop} (player.{attribute})")

    # actually sets the attribute, using the right data type
    get_player(target).__setattr__(attribute, (str, str, int, int, bool, str, str, str)[prop](data))
    await update_manifest()

# allows us to view any player data
@bot.command(name="view_player")
@commands.has_permissions(administrator=True)
async def view_player_command(ctx: commands.Context, identifier: str):

    # gets a player from the provided identifier
    player = get_player(identifier)
    if player is None:
        await ctx.send(f"No player by that identifier found!")
        return
    
    # replies with the found player data!
    await ctx.send(f"Found a player matching that identifier!\n\
                   `{player.IDENTIFIER}` (<@{player.DISCORD_ID}>)\n\
                   Rolename: {player.ROLENAME} ({'Town Mafia Neutral'.split()[alignment_by_role[player.ROLENAME.lower()]]})\n\
                   Player Channel: <#{player.BOUND_CHANNEL}>\n\
                   Alive: {player.ALIVE} (Notes: {player.NOTES})")
    
def count_votes(phase : int = -1):
    # default value is -1, use CURRENT_PHASE value if so

    if phase == -1: phase = CURRENT_PHASE
    all_votes = [item["target"] for item in database_votes.find({"phase": phase})]
    counted_votes = {vote : all_votes.count(vote) for vote in set(all_votes)}
    return dict(sorted(counted_votes.items(), key= lambda x:x[1], reverse=True))

def find_nonvoters(phase: int = -1):
    all_voters = [item["submitter"] for item in database_votes.find({"phase": phase})]
    return [player.IDENTIFIER for player in all_players if not player.IDENTIFIER in all_voters and player.ALIVE]


# allows us to view all actions
@bot.command(name="view_actions")
@commands.has_permissions(administrator=True)
async def view_actions_command(ctx: commands.Context, phase: int = -1):

    # default value is -1, use CURRENT_PHASE value if so
    if phase == -1: phase = CURRENT_PHASE

    # gets all actions fulfilling this
    all_votes = database_votes.find({"phase": phase})

    await ctx.send("All votes:\n" + "\n".join([f"`{x['submitter']}` voted for `{x['target']}`" for x in all_votes]))
    counted_votes = count_votes(phase)
    await ctx.send("Vote Count:\n" + "\n".join([f"'{get_player(x).NICKNAME}' was voted {counted_votes[x]} times" for x in counted_votes]))




# allows us to view global game data
@bot.command(name="view_global")
@commands.has_permissions(administrator=True)
async def view_global_command(ctx: commands.Context):
    await ctx.reply(f"All current data for the ongoing game (on autoplay: {Serverdata.use_loop}):\n\
                    Phase {CURRENT_PHASE} ({get_phase_identifier(CURRENT_PHASE)})\n\
                    Wiretaps: {wiretaps} ")
    await ctx.reply("Private Channels:\n" + "\n".join([f"{', '.join([f'`{participant.IDENTIFIER if isinstance(participant, Player) else participant}`' for participant in private_channels[channel_id][1]])}" for channel_id in private_channels]))


def remove_recorded_vote(submitter : str):
    database_votes.delete_many({
        "submitter": submitter
        })

def clear_votes():
    database_votes.drop()
    
# records an instance of submitter voting for target in the database, given the identifier of both
def record_vote(submitter: str, target: str):

    # finds any previous votes the submitter has locked in the database for this phase (this returns None appropriately) 
    previous_vote = database_votes.find_one({
        "submitter": submitter,
        "phase": CURRENT_PHASE
        })

    # if there isn't a previous vote, insert a vote with the current data
    if previous_vote is None:
        database_votes.insert_one({
            "submitter": submitter,
            "target": target,
            "phase": CURRENT_PHASE,
            "time": datetime.now()
        })
        return
    
    # if there is, update the database entry accordingly (new target, updated time)
    database_votes.update_one(
        {
            "submitter": submitter,
            "phase": CURRENT_PHASE
        },
        {
            "$set": {"target": target},
            "$currentDate": {"time": True}
        }
    )

# command to vote during the day
@bot.command(name="vote")
async def vote(ctx: commands.Context, *targets):

    # only player channel voting is allowed
    if ctx.channel.category.id != CategoryIDs.player_channels.value:
        await ctx.send("You can only vote in your player channel!")
        return
    
    # submitter is the player whose channel we're in, error stores what went wrong
    error: str = ""
    submitter: str = get_player(ctx.channel.id).IDENTIFIER

    # if we're trying to see the action
    if targets[0] in ("view", "plan"):
        previous_action = database_votes.find_one({
            "submitter": submitter,
            "phase": CURRENT_PHASE
        })
        await ctx.send("You haven't yet submitted a vote this phase!" if previous_action is None
                       else f"Your submitted vote: <@{get_player(previous_action['target']).DISCORD_ID}>")
        return
    
    # depending on what they provided as arguments, log an appropriate error / record the vote
    match targets:

        case _ if not get_player(submitter).ALIVE:                      # you have to be alive to vote
            error = f"You can't vote after you've died!"

        case []:                                                        # you have to provide an argument
            error = f"You need to provide a player to vote for!"

        case _ if not CURRENT_PHASE % 2:                                # phase must be 1 mod 2 (day)
            error = f"You can only vote during day phases!"
            
        case _ if CURRENT_PHASE == 1:                                   # but not 1 exactly (day 0)
            error = f"There's no lynch on Day 1!"

        case [_, *extra] if extra:                                      # can't provide multiple arguments
            error = f"You can only vote for 1 player, but you voted for {len(extra) + 1}!"

        case ["nobody"]:                                                # voting for "nobody": confirm, log, record
            await ctx.send(f"Successfully voted for nobody!")
            await log(f"{submitter} voted for nobody")
            record_vote(submitter, "nobody")
            return

        case ["abstain"]:                                               # voting for "nobody": confirm, log, record
            await ctx.send(f"Successfully removed your vote!")
            await log(f"{submitter} voted for abstain")
            record_vote(submitter, "abstain")
            return

        case [identifier] if (target := get_player(identifier)) is None:    # voting for an invalid target
            error = f"No player by that identifier was found - please use a code from #ship-manifest or a Discord ID, or use 'nobody' / 'abstain'."

        case _ if not target.ALIVE:                                     # can't vote for a dead player 
            error = f"You can't vote for a dead player!"

    # if there's an error, log it and quit
    if error:
        await ctx.send(error)
        return

    # records the vote in the database
    record_vote(submitter, target.IDENTIFIER)
    
    # if successful, log the vote and confirm it to the player
    await ctx.send(f"Successfully voted for <@{target.DISCORD_ID}>!")
    await log(f"{submitter} voted for {target.IDENTIFIER}")

# manually runs distribute_messages
@bot.command(name="manual_distribute_messages")
@commands.has_permissions(administrator=True)
async def manual_distribute_messages(ctx: commands.Context):
    await log(f"Distributing messages based on manual trigger")
    await distribute_messages()

# manually runs handle_deaths
@bot.command(name="manual_handle_deaths")
@commands.has_permissions(administrator=True)
async def handle_deaths(ctx: commands.Context):
    await log(f"Handling deaths  based on manual trigger")
    await handle_deaths()
        
# manually runs process tasks
@bot.command(name="manual_process_tasks")
@commands.has_permissions(administrator=True)
async def manual_process_tasks(ctx: commands.Context):
    await log(f"Completing tasks based on manual trigger")
    await process_tasks()
    
# distributes messages according to _messages.txt
async def distribute_messages():
    await log(f"Distributing messages for phase {CURRENT_PHASE}")
    
    # read in from text file input
    with open("_messages.txt") as f:
        messages = f.read().split("&")
        
    # for each message in the stack, separated by section character,
    for message in messages:

        # to save us getting hit by weird errors
        if "\n" not in message:
            continue

        # pull out and tidy up its recipient channel 
        target, content = message.split("\n", 1)
        target = target.lower().strip().split()[0]
        content = content.strip()

        # find the target channel based on target and content
        target_channel_id = 0
        recipient = None

        # ignore blank messages
        match target, content:
            case _, "": continue

            # sends to the specified channel names (with aliases)
            case "log", _:
                target_channel_id = ChannelIDs.log.value
            case ("main" | "announcements"), _:
                target_channel_id = ChannelIDs.announcements.value
            case ("waitlist" | "waitlisters" | "waitlist_chat"), _:
                target_channel_id = ChannelIDs.waitlist_chat.value
            case ("spec" | "specs" | "spectators" | "spectator_chat"), _:
                target_channel_id = ChannelIDs.spectator_chat.value
            case ("mafia"), _:
                target_channel_id = ChannelIDs.mafia_chat.value

            # if it's a piece of player-identifying data, get the channel associated with that player
            case identifier, _:
                if (recipient := get_player(identifier)) is not None:
                    target_channel_id = recipient.BOUND_CHANNEL
                    content = content + f"\n\n<@{recipient.DISCORD_ID}>"

        # tidying up content
        for pattern in findall("%[a-zA-Z0-9_]+", content):
            if (pingable := get_player(pattern[1:].lower())) is not None:
                content = content.replace(pattern, f"<@{pingable.DISCORD_ID}>")
        content = content.replace("%player", f"<@&{RoleIDs.alive.value}>")

        # actually send the message and pin it
        try:
            messagetopin = await bot.get_channel(target_channel_id).send(content)
            await messagetopin.pin()
        except:
            await log(f"Error processing message {content}")

        # forward messages meant for mafia to the mafia results channel
        if recipient is not None and alignment_by_role[recipient.ROLENAME] == 1:
            await bot.get_channel(ChannelIDs.mafia_results.value).send(f"Results for <@{recipient.DISCORD_ID}>:\n\n" + content)

# handles deaths according to _deaths.txt
async def handle_deaths():
    await log(f"Handling deaths")

    # read in from text file input
    with open("_deaths.txt") as f:
        deaths = f.read().splitlines()
    deaths = [i for i in deaths if i and (not i.startswith("#"))]
    
    # for each death, get the player who died, what they died to (for the log), and their manifest notes
    for death in deaths:
        try:
            player, status, notes = death.split(maxsplit=2)
            player = get_player(player)

            # if they're already dead, there's no point
            if player is None: continue
            if player.ALIVE and status == "death":

                # set them to not-alive, and set their notes field for manifest 
                player.ALIVE = False
                player.NOTES = f"- {notes}, died {get_phase_identifier(CURRENT_PHASE - 1, False)}"

                # then log this
                await log(f"{player.NICKNAME} died: setting notes to `{player.NOTES}`")

                # add role Dead // remove role Alive
                member: disnake.Member = guild.get_member(player.DISCORD_ID)
                await member.add_roles(guild.get_role(RoleIDs.dead.value))
                await member.remove_roles(guild.get_role(RoleIDs.alive.value))
            if (not player.ALIVE) and status == "revive":
                # set them to not-alive, and set their notes field for manifest 
                player.ALIVE = True
                player.NOTES = f"- {notes}, was revived {get_phase_identifier(CURRENT_PHASE - 1, False)}"

                # then log this
                await log(f"{player.NICKNAME} was revived: setting notes to `{player.NOTES}`")

                # add role Alive // remove role Dead
                member: disnake.Member = guild.get_member(player.DISCORD_ID)
                await member.add_roles(guild.get_role(RoleIDs.alive.value))
                await member.remove_roles(guild.get_role(RoleIDs.dead.value))

        
        # if something goes wrong while handing a death, log it
        except: await log(f" encountered error while handling death: {death}")

    # update the ship manifest to deal with the new roles
    await update_manifest()


# processes tasks according to _tasks.txt
async def process_tasks():
    await log(f"Processing tasks")

    # read in from text file input
    with open("_tasks.txt") as f:
        tasks = f.readlines()

    for task in tasks:
        #try:
        await process_individual_task(task)
        #except: await log(f" encountered error while handling task: {task}")

# process each of these
async def process_individual_task(task):
    
    global wiretaps
    match task.strip().split():

        # a comment or blank line - do nothing!
        case ["#", *_]: pass
        case ["&", *_]: pass
        case []: pass

        case ["CREATE-WIRETAP", source_id, destination_id, anonymous, alias]:
            await log(f"Creating wiretap from {source_id} to {destination_id}, {anonymous}, with alias {alias}")
            if anonymous == "True":
                wiretaps.append(ChannelWiretap(int(source_id), int(destination_id), True, alias))
            else:
                wiretaps.append(ChannelWiretap(int(source_id), int(destination_id), False))
        
        case ["REMOVE-WIRETAP", source_id, destination_id]:
            await log(f"Removing wiretap from {source_id} to {destination_id}")
            wiretaps = [ x for x in wiretaps if x.source != int(source_id) or x.destination != int(destination_id)]

        # makes a night chat with the specified name, targets. keep_open indicates whether it stays open at phase end
        case ["MAKE-NIGHT-CHAT", channel_name, keep_open, *targets]:
            await log(f"creating night chat: {targets}")
            main_category = bot.get_channel(ChannelIDs.private_chat_base.value).category    
            channel = await guild.create_text_channel(name=channel_name, category=main_category,
                                    overwrites={
                                        guild.get_member(get_player(target).DISCORD_ID): disnake.PermissionOverwrite(view_channel=True)
                                        for target in targets
                                    })
            private_channels[channel.id] = (channel_name,  targets, bool(keep_open))
            print(channel.id)
            await set_permissions(role=RoleIDs.alive.value, channel=channel.id, unlocked=True)
            await channel.set_permissions(guild.get_role(RoleIDs.spectator.value), overwrite=disnake.PermissionOverwrite(view_channel=True))
        
        #Closes a night chat with a specific id
        case ["CLOSE-NIGHT-CHAT", channel_id]:
            channel = bot.get_channel(int(channel_id))
            channel_name = private_channels[int(channel_id)][0]
            private_channels.pop(int(channel_id), None)
            await set_permissions(role=RoleIDs.alive.value, channel=channel.id, unlocked=False)
            await log(f"closed chat {channel_name}")


# reminder before phasechange loop: runs every day at 6pm
async def reminder():

    await bot.wait_until_ready()

    # the reminder for end of phase approaching
    await log(f"Sending reminder for phase {CURRENT_PHASE}")
    message = ""

    match CURRENT_PHASE:
        case 0:
            return
        case 1:
            message = f"<@&{RoleIDs.alive.value}> Night 1 is starting soon!"
        case phase if phase % 2:
            message = f"<@&{RoleIDs.alive.value}> {get_phase_identifier(CURRENT_PHASE)} is ending in 6 hours! Remember to submit your votes using `>vote` in your player channel." 
        case phase if not phase % 2:
            message = f"<@&{RoleIDs.alive.value}> {get_phase_identifier(CURRENT_PHASE)} is ending in 6 hours! Remember to submit your actions in your player channel." 

    channel = bot.get_channel(ChannelIDs.announcements.value) 
    await channel.send(message)

# end of night phase: runs every day at 9pm
async def night_end(silent : False):
    global CURRENT_PHASE

    await bot.wait_until_ready()

    if not silent:
    # the reminder for end of phase approaching
        await log(f"Sending phasechange start warning for phase {CURRENT_PHASE}")
        if CURRENT_PHASE > 1 and not CURRENT_PHASE % 2:
            await bot.get_channel(ChannelIDs.announcements.value).send(f"{get_phase_identifier(CURRENT_PHASE)} has ended! All night results will be sent out and the game will resume in 1 hour. Channels are being locked now.")

        elif CURRENT_PHASE >= 1:
            await bot.get_channel(ChannelIDs.announcements.value).send(f"{get_phase_identifier(CURRENT_PHASE)} has ended! Day results will be posted and night will begin in 1 hour.")

    # lock all channels which shouldn't have night communications
    await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.public_chat.value, unlocked=False)
    await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.important_info.value, unlocked=False)

    if indiv_perms:
        for player in all_players:
            if player.ALIVE:
                await set_permissions(player=player.DISCORD_ID, channel=ChannelIDs.public_chat.value, unlocked=False)
                await set_permissions(player=player.DISCORD_ID, channel=ChannelIDs.important_info.value, unlocked=False)
            else:
                await set_permissions(player=player.DISCORD_ID, channel=ChannelIDs.dead_chat.value, unlocked=False)
                await set_permissions(player=player.DISCORD_ID, channel=ChannelIDs.dead_memes.value, unlocked=False)
    else:
        for channel in guild.get_channel(ChannelIDs.private_chat_base.value).category.channels:
            if channel.name.startswith(get_phase_identifier(CURRENT_PHASE, False).lower()):
                await set_permissions(role=RoleIDs.alive.value, channel=channel.id, unlocked=False)
    for channel in private_channels:
        if private_channels[channel][2]:
            await set_permissions(role=RoleIDs.alive.value, channel=channel.id, unlocked=True)


# end of phasechange loop: runs every day at 10pm
async def phasechange(silent : False):

    await bot.wait_until_ready()

    # sets the global CURRENT_PHASE variable to the phase number
    # 1, 3, 5, 7 etc. are D0, D1, D2, D3... and 2, 4, 6, 8 etc. are N1, N2, N3, N4...
    global CURRENT_PHASE
    # actually sets the value
    await log(f"Changing phase from {get_phase_identifier(CURRENT_PHASE, False)} to {get_phase_identifier(CURRENT_PHASE + 1, False)}")
    CURRENT_PHASE += 1

    # distribute all necessary messages
    await distribute_messages()

    # handle relevant deaths
    await handle_deaths()

    # process tasks
    await process_tasks()

    if not silent:
        # sends and pins a message announcing that a phase has started
        messagetopin = await bot.get_channel(ChannelIDs.public_chat.value).send(f"Start of {get_phase_identifier(CURRENT_PHASE)}.")
        try: 
            await messagetopin.pin()
        except:  
            await log("failed pin")
            print("failed pin")


    # night phase!
    if not CURRENT_PHASE % 2:
        if not silent:
            # ping players that the new phase has begun
            await bot.get_channel(ChannelIDs.announcements.value).send(f"<@&{RoleIDs.alive.value}> {get_phase_identifier(CURRENT_PHASE)} has begun! Head to your player channels to submit your actions within the next 23 hours.")

    # day phase!
    else:
        await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.dead_chat.value, unlocked=False)
        if indiv_perms:
            for player in all_players:
                if player.ALIVE:
                    await set_permissions(player=player.DISCORD_ID, channel=ChannelIDs.public_chat.value, unlocked=True)
                    await set_permissions(player=player.DISCORD_ID, channel=ChannelIDs.important_info.value, unlocked=True)
                else:
                    await set_permissions(player=player.DISCORD_ID, channel=ChannelIDs.dead_chat.value, unlocked=True)
                    await set_permissions(player=player.DISCORD_ID, channel=ChannelIDs.dead_memes.value, unlocked=True)
        else:
        # unlock all channels that can be unlocked
            await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.public_chat.value, unlocked=True)
            await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.important_info.value, unlocked=True)
        if not silent:
            # ping players
            if CURRENT_PHASE == 1:
                await bot.get_channel(ChannelIDs.announcements.value).send(f"<@&{RoleIDs.alive.value}> The game has begun! Day 1 will last for 24 hours, during which <#{ChannelIDs.public_chat.value}> is open for discussion.")
                return

            await bot.get_channel(ChannelIDs.announcements.value).send(f"<@&{RoleIDs.alive.value}> {get_phase_identifier(CURRENT_PHASE)} has begun! <#{ChannelIDs.public_chat.value}> is now open, and your night results are available in your player channels.")

# for all three loops, allows them to be run as commands as well as on schedule!

# loops at the correct times for each of the three:
@tasks.loop(time=Serverdata.times_reminder)
async def loop_helper_reminder():
    if Serverdata.use_loop: 
        await reminder()
    #else: await log("time for reminder, but game looping is off. use `>manual_reminder` to run this!")

@tasks.loop(time=Serverdata.times_phasechange_start)
async def loop_helper_night_end():
    if Serverdata.use_loop: await night_end(False )
    #else: await log("time for night end, but game looping is off. use `>manual_night_end` to run this!")

@tasks.loop(time=Serverdata.times_phasechange_end)
async def loop_helper_phasechange():
    if Serverdata.use_loop and Serverdata.end_phase_on_loop: await phasechange(False)
    #else: await log("time for phase change, but game looping is off. use `>manual_phasechange` to run this!")


# allows each of the three to be run manually whenever
@bot.command(name="manual_reminder")
@commands.has_permissions(administrator=True)
async def manual_helper_reminder(ctx: commands.Context): await reminder()

@bot.command(name="manual_night_end")
@commands.has_permissions(administrator=True)
async def manual_helper_night_end(ctx: commands.Context): await night_end(False )

@bot.command(name="manual_phasechange")
@commands.has_permissions(administrator=True)
async def manual_helper_phasechange(ctx: commands.Context): await phasechange(False)


# do we want to run the game on a loop?
#@bot.command(name="toggleloop")
#@commands.has_permissions(administrator=True)
#async def toggle_running_game_on_loop(ctx: commands.Context):

    # flips the value and confirms in chat
#    global RUN_GAME_ON_LOOP
#    RUN_GAME_ON_LOOP = not RUN_GAME_ON_LOOP
#    await ctx.reply(f"Set automatic looping to {RUN_GAME_ON_LOOP}.")

# shows the help command
@bot.command(name="help")
async def display_help_command(ctx: commands.Context):

    if ctx.channel.category_id in (CategoryIDs.player_channels.value, CategoryIDs.mafia.value):
        await ctx.send(help_command_text_global)
    if ctx.channel.category_id == CategoryIDs.mafia.value:
        await ctx.send(help_command_text_hackers)
    if ctx.author.guild_permissions.administrator:
        await ctx.send(help_command_text_me)



# the main process which runs for every message on the server
@bot.event
async def on_message(message: disnake.Message):
    
    if(Serverdata.SERVER_ID != message.guild.id): return

    # step 1: do nothing if a bot sent the message
    if message.author.bot: return

    # step 2: do nothing if not in a category we might need to deal with at all
    if category_filter(message, strict=False): return

    # step 3: if the message needs to be redirected, do so
    await handle_redirects(message)

    # step 4: do nothing if not in a category we might need to deal with for commands
    if category_filter(message, strict=True): return

    # step 5: handle all commands in the message
    await bot.process_commands(message)

@bot.event
async def on_ready():

    global all_players, wiretaps, CURRENT_PHASE

    # sets the bot's status
    await bot.change_presence(activity=disnake.Game(name="Rebooting..."))

    # do we run the game on an automatic loop, or are we just doing this manually?

    load_players_from_database()

    # sets guild to the discord server, and removes the help command to avoid spoilers
    global guild
    guild = bot.get_guild(Serverdata.SERVER_ID)

    # if the current phase is an even number (night), turn off talking in port, otherwise allow it
    await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.public_chat.value, unlocked=bool(CURRENT_PHASE%2))
    await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.important_info.value, unlocked=bool(CURRENT_PHASE%2))
    
    # updates the ship-manifest
    await update_manifest()
    await log("------- STARTUP SEQUENCE FINISHED: BOT RESTARTED -------")

    # sets the bot's status
    await bot.change_presence(activity=disnake.Game(name="Minr Mafia"))

# if administrator requests a shutdown, trigger it as normal
@bot.command(name="shutdown")
@commands.has_permissions(administrator=True)
async def shutdown(ctx: commands.Context):

    # raising a KeyboardInterrupt does the same thing as interrupting from console
    await ctx.reply(f"Disconnecting! Running quit process.")
    raise KeyboardInterrupt


@bot.command(name="remove_jail_wiretap")
@commands.has_permissions(administrator=True)
async def remove_jail_wiretap(ctx: commands.Context):
    await ctx.reply(f"Removing jail wiretap")

@bot.command(name="reset_wiretaps")
@commands.has_permissions(administrator=True)
async def reset_wiretaps(ctx: commands.Context):
    global wiretaps
    wiretaps = []

@bot.command(name="set_phase")
@commands.has_permissions(administrator=True,)
async def reset_wiretaps(ctx: commands.Context, phase : int):
    global CURRENT_PHASE
    CURRENT_PHASE = phase

    if  CURRENT_PHASE % 2:
    # day phase!
        # unlock all channels that can be unlocked
        await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.public_chat.value, unlocked=True)
        await set_permissions(role=RoleIDs.alive.value, channel=ChannelIDs.important_info.value, unlocked=True)

# starts the loops
loop_helper_phasechange.start()
loop_helper_night_end.start()
loop_helper_reminder.start()

@bot.command(name="publish_vote_count")
@commands.has_permissions(administrator=True)
async def publish_vote_count(ctx: commands.Context, public):
    if public == "True":
        channel = bot.get_channel(ChannelIDs.announcements.value)
    else:
        channel = bot.get_channel(ChannelIDs.log.value)
    counted_votes = count_votes(CURRENT_PHASE)
    await channel.send("Vote Count Update:\n" + "\n".join([f"{x} was voted by {counted_votes[x]} player(s)" for x in counted_votes]))
    nonvoters = find_nonvoters(CURRENT_PHASE)
    await channel.send("Nonvoters:\n" + ", ".join(nonvoters))


@bot.command(name="remove_vote")
@commands.has_permissions(administrator=True)
async def remove_vote(ctx: commands.Context, target):
    remove_recorded_vote(target)

@bot.command(name="manual_clear_votes")
@commands.has_permissions(administrator=True)
async def manual_clear_votes(ctx: commands.Context):
    clear_votes()

try: bot.run(Serverdata.bot_id)
# exit / shutoff code
finally:

    print("\nShutting down bot!")

    timestamp = save_players_to_database()
    print(f"Saved player data state with timestamp {timestamp}.")

    print("Completed shutdown process, exiting program.")
