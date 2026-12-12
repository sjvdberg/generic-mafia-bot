import disnake
from core.state import GamePhase, GameSession
from core.serverdata import Serverdata, RoleIDs, ChannelIDs
from core.utils import log, get_player, update_player_list, set_permissions, publish_vote_count
from core.db import save_players_to_database
from game.gamedata_loader import load_gamedata
from game.wiretap import ChannelWiretap
from re import findall
import traceback


# distributes messages according to _messages.txt
async def distribute_messages(bot):
    await log(bot, f"Distributing messages for phase {bot.session.current_phase}")
    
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
                if (recipient := get_player(bot.session, identifier)) is not None:
                    target_channel_id = recipient.BOUND_CHANNEL
                    content = content + f"\n\n<@{recipient.DISCORD_ID}>"
                else:
                    await log(bot, f"Unknown message target: {identifier}")
                    continue

        content = content.replace("%player", f"<@&{RoleIDs.alive.value}>")
        # tidying up content
        for pattern in findall("%[a-zA-Z0-9_]+", content):
            if (pingable := get_player(bot.session, pattern[1:].lower())) is not None:
                content = content.replace(pattern, f"<@{pingable.DISCORD_ID}>")
        

        # actually send the message and pin it
        try:
            messagetopin = await bot.get_channel(target_channel_id).send(content)
            await messagetopin.pin()
        except:
            await log(bot, f"Error processing message {content}")

        # forward messages meant for mafia to the mafia results channel
        alignment_by_role = load_gamedata()[0]
        if recipient is not None and alignment_by_role[recipient.ROLENAME.lower()] == 1:
            await bot.get_channel(ChannelIDs.mafia_results.value).send(f"Results for <@{recipient.DISCORD_ID}>:\n\n" + content)

# handles deaths according to _deaths.txt

async def handle_deaths(bot):
    await log(bot, "Handling deaths")

    guild = bot.get_guild(Serverdata.SERVER_ID)
    dead_role = guild and guild.get_role(RoleIDs.dead.value)
    alive_role = guild and guild.get_role(RoleIDs.alive.value)
    if guild is None or dead_role is None or alive_role is None:
        await log(bot, f"Setup problem: guild={guild}, dead={dead_role}, alive={alive_role}")
        return

    with open("_deaths.txt", encoding="utf-8") as f:
        lines = [l.strip() for l in f]
    deaths = [l for l in lines if l and not l.startswith("#")]

    for death in deaths:
        try:
            ident, status, notes = death.split(maxsplit=2)
            status = status.lower()

            player = get_player(bot.session, ident)
            if player is None:
                await log(bot, f"No player found for `{ident}`")
                continue

            if status == "death":
                add, remove, alive, verb = dead_role, alive_role, False, "died"
            elif status == "revive":
                add, remove, alive, verb = alive_role, dead_role, True, "was revived"
            else:
                await log(bot, f"Unknown status `{status}` in: {death}")
                continue

            member = guild.get_member(int(player.DISCORD_ID))
            if member is None:  # not cached -> ask the API
                member = await guild.fetch_member(int(player.DISCORD_ID))

            # roles first, so a failure doesn't leave the player half-updated
            # (always applied, so re-running the file fixes anyone stuck)
            await member.add_roles(add)
            await member.remove_roles(remove)

            if player.ALIVE != alive:
                player.ALIVE = alive
                phase = GameSession.get_phase_identifier(bot.session, offset =  -1)
                player.NOTES = f"- {notes}, {verb} {phase}"
                await log(bot, f"{player.NICKNAME} {verb}: setting notes to `{player.NOTES}`")

        except Exception:
            tb = traceback.format_exc()[-1500:]
            await log(bot, f"Error handling `{death}`:\n```{tb}```")

    await update_player_list(bot)
    save_players_to_database(bot.session)


# processes tasks according to _tasks.txt
async def process_tasks(bot):
    await log(bot, f"Processing tasks")

    # read in from text file input
    with open("_tasks.txt") as f:
        tasks = f.readlines()

    for task in tasks:
        try:
            await process_individual_task(bot, task)
        except: 
            await log(bot, f" encountered error while handling task: {task}")

# process each of these
async def process_individual_task(bot, task):
    
    guild = bot.get_guild(Serverdata.SERVER_ID)
    match task.strip().split():

        # a comment or blank line - do nothing!
        case ["#", *_]: pass
        case ["&", *_]: pass
        case []: pass

        case ["CREATE-WIRETAP", source_id, destination_id, anonymous, alias]:
            await log(bot, f"Creating wiretap from {source_id} to {destination_id}, {anonymous}, with alias {alias}")
            if anonymous == "True":
                bot.session.wiretaps.append(ChannelWiretap(int(source_id), int(destination_id), True, alias))
            else:
                bot.session.wiretaps.append(ChannelWiretap(int(source_id), int(destination_id), False))
        
        case ["REMOVE-WIRETAP", source_id, destination_id]:
            await log(bot, f"Removing wiretap from {source_id} to {destination_id}")
            bot.session.wiretaps = [ x for x in bot.session.wiretaps if x.source != int(source_id) or x.destination != int(destination_id)]

        # makes a night chat with the specified name, targets. keep_open indicates whether it stays open at phase end
        case ["MAKE-NIGHT-CHAT", channel_name, keep_open, *targets]:
            await log(bot, f"creating night chat: {targets}")
            main_category = bot.get_channel(ChannelIDs.private_chat_base.value).category    
            channel = await guild.create_text_channel(name=channel_name, category=main_category,
                                    overwrites={
                                        guild.get_member(get_player(bot.session, target).DISCORD_ID): disnake.PermissionOverwrite(view_channel=True)
                                        for target in targets
                                    })
            bot.session.private_channels[channel.id] = (channel_name,  targets, keep_open.strip().lower() in ("true", "1", "yes"))
            await set_permissions(bot, role=RoleIDs.alive.value, channel=channel.id, unlocked=True)
            await channel.set_permissions(bot, guild.get_role(RoleIDs.spectator.value), overwrite=disnake.PermissionOverwrite(view_channel=True))
        
        #Closes a night chat with a specific id
        case ["CLOSE-NIGHT-CHAT", channel_id]:
            channel = bot.get_channel(int(channel_id))
            channel_name = bot.session.private_channels[int(channel_id)][0]
            bot.session.private_channels.pop(int(channel_id), None)
            await set_permissions(bot, role=RoleIDs.alive.value, channel=channel.id, unlocked=False)
            await log(bot, f"closed chat {channel_name}")

# reminder before phasechange loop: runs every day at 6pm
async def reminder(bot):
    if bot.session.state != GamePhase.IN_GAME:
        await log(bot, f"reminder time, but there is no game going on.")
        return
        

    await bot.wait_until_ready()

    # the reminder for end of phase approaching
    current_phase = bot.session.current_phase
    await log(bot, f"Sending reminder for phase {current_phase}")
    message = ""

    match current_phase:
        case 0:
            return
        case 1:
            message = f"<@&{RoleIDs.alive.value}> Day 1 is ending in 6 hours. Rember to submit your actions in your player channel. "
        case phase if phase % 2:
            message = f"<@&{RoleIDs.alive.value}> {bot.session.get_phase_identifier(bot.session)} is ending in 6 hours! Remember to submit your votes using `>vote` in your player channel." 
        case phase if not phase % 2:
            message = f"<@&{RoleIDs.alive.value}> {bot.session.get_phase_identifier(bot.session)} is ending in 6 hours! Remember to submit your actions in your player channel." 
            publish_vote_count(bot, True)

    channel = bot.get_channel(ChannelIDs.announcements.value) 
    await channel.send(message)

# end of night phase: runs every day at 9pm
async def night_end(bot, silent : False):
    if bot.session.state != GamePhase.IN_GAME:
        await log(bot, f"phase close time, but there is no game going on.")
        return
    current_phase = bot.session.current_phase

    await bot.wait_until_ready()

    if not silent:
    # the reminder for end of phase approaching
        await log(bot, f"Sending phasechange start warning for phase {current_phase}")
        if current_phase > 1 and not current_phase % 2:
            await bot.get_channel(ChannelIDs.announcements.value).send(f"{GameSession.get_phase_identifier(bot.session)} has ended! All night results will be sent out and the game will resume in 1 hour. Channels are being locked now.")

        elif current_phase >= 1:
            await bot.get_channel(ChannelIDs.announcements.value).send(f"{GameSession.get_phase_identifier(bot.session)} has ended! Day results will be posted and night will begin in 1 hour.")

    # lock all channels which shouldn't have night communications
    await set_permissions(bot, role=RoleIDs.alive.value, channel=ChannelIDs.public_chat.value, unlocked=False)
    await set_permissions(bot, role=RoleIDs.alive.value, channel=ChannelIDs.important_info.value, unlocked=False)

    if Serverdata.indiv_perms:
        for player in bot.session.players.values:
            if player.ALIVE:
                await set_permissions(bot, player=player.DISCORD_ID, channel=ChannelIDs.public_chat.value, unlocked=False)
                await set_permissions(bot, player=player.DISCORD_ID, channel=ChannelIDs.important_info.value, unlocked=False)
            else:
                await set_permissions(bot, player=player.DISCORD_ID, channel=ChannelIDs.dead_chat.value, unlocked=False)
                await set_permissions(bot, player=player.DISCORD_ID, channel=ChannelIDs.dead_memes.value, unlocked=False)
    else:
        guild = bot.get_guild(Serverdata.SERVER_ID)
        for channel in guild.get_channel(ChannelIDs.private_chat_base.value).category.channels:
            if channel.name.startswith(GameSession.get_phase_identifier(bot.session, False).lower()):
                await set_permissions(bot, role=RoleIDs.alive.value, channel=channel.id, unlocked=False)
    for channel in bot.session.private_channels:
        if bot.session.private_channels[channel][2]:
            await set_permissions(bot, role=RoleIDs.alive.value, channel=channel.id, unlocked=True)


# end of phasechange loop: runs every day at 10pm
async def phasechange(bot, silent : False):
    if bot.session.state != GamePhase.IN_GAME:
        await log(bot, f"phase change time, but there is no game going on.")
        return
    await bot.wait_until_ready()

    # sets the global CURRENT_PHASE variable to the phase number
    # 1, 3, 5, 7 etc. are D0, D1, D2, D3... and 2, 4, 6, 8 etc. are N1, N2, N3, N4...
    current_phase = bot.session.current_phase
    # actually sets the value
    await log(bot, f"Changing phase from {GameSession.get_phase_identifier(bot.session, False)}")
    bot.session.advance()
    current_phase = bot.session.current_phase

    # distribute all necessary messages
    await distribute_messages(bot)

    # handle relevant deaths
    await handle_deaths(bot)

    # process tasks
    await process_tasks(bot)

    if not silent:
        # sends and pins a message announcing that a phase has started
        messagetopin = await bot.get_channel(ChannelIDs.public_chat.value).send(f"Start of {GameSession.get_phase_identifier(bot.session)}.")
        try: 
            await messagetopin.pin()
        except:  
            await log("failed pin")
            print("failed pin")

    # night phase!
    if not current_phase % 2:
        if not silent:
            # ping players that the new phase has begun
            await bot.get_channel(ChannelIDs.announcements.value).send(f"<@&{RoleIDs.alive.value}> {GameSession.get_phase_identifier(bot.session)} has begun! Head to your player channels to submit your actions within the next 23 hours.")

    # day phase!
    else:
        await set_permissions(bot, role=RoleIDs.alive.value, channel=ChannelIDs.dead_chat.value, unlocked=False)
        if Serverdata.indiv_perms:
            for player in bot.session.players.values:
                if player.ALIVE:
                    await set_permissions(bot, player=player.DISCORD_ID, channel=ChannelIDs.public_chat.value, unlocked=True)
                    await set_permissions(bot, player=player.DISCORD_ID, channel=ChannelIDs.important_info.value, unlocked=True)
                else:
                    await set_permissions(bot, player=player.DISCORD_ID, channel=ChannelIDs.dead_chat.value, unlocked=True)
                    await set_permissions(bot, player=player.DISCORD_ID, channel=ChannelIDs.dead_memes.value, unlocked=True)
        else:
        # unlock all channels that can be unlocked
            await set_permissions(bot, role=RoleIDs.alive.value, channel=ChannelIDs.public_chat.value, unlocked=True)
            await set_permissions(bot, role=RoleIDs.alive.value, channel=ChannelIDs.important_info.value, unlocked=True)
        if not silent:
            # ping players
            if current_phase == 1:
                await bot.get_channel(ChannelIDs.announcements.value).send(f"<@&{RoleIDs.alive.value}> The game has begun! Day 1 will last for 24 hours, during which <#{ChannelIDs.public_chat.value}> is open for discussion.")
                return

            await bot.get_channel(ChannelIDs.announcements.value).send(f"<@&{RoleIDs.alive.value}> {GameSession.get_phase_identifier(bot.session)} has begun! <#{ChannelIDs.public_chat.value}> is now open, and your night results are available in your player channels.")

# for all three loops, allows them to be run as commands as well as on schedule!