import disnake
from core.serverdata import Serverdata, ChannelIDs
from game.player import Player
from core.db import count_votes, find_nonvoters


# logs a message
async def log(bot, data: str):
    await bot.get_channel(ChannelIDs.log.value).send(data)

# gets a player object from any identifiable data
def get_player(session, data) -> Player | None:
    key = str(data).lower()
    for player in session.players.values():
        if key in (
            str(player.IDENTIFIER).lower(),
            str(player.NICKNAME).lower(),
            str(player.DISCORD_ID),
            str(player.BOUND_CHANNEL),
        ):
            return player
    return None


async def set_permissions(
    bot,
    *,
    player: int | None = None,
    role: int | None = None,
    channel: int | None = None,
    category: bool = False,
    unlocked: bool | None = True) -> None:
    """Lock or unlock a channel (or its category) for one member or role."""

    guild = bot.get_guild(Serverdata.SERVER_ID)
    if guild is None:
        raise RuntimeError("Guild not in cache — call after on_ready.")

    target = guild.get_role(role) if role else guild.get_member(player)
    if target is None:
        raise ValueError(f"No such role/member: {role or player}")

    discord_channel = bot.get_channel(channel)
    if discord_channel is None:
        raise ValueError(f"No such channel: {channel}")

    overwrite = disnake.PermissionOverwrite(
        send_messages=unlocked,
        send_messages_in_threads=unlocked,
        create_public_threads=unlocked,
    )

    scope = discord_channel.category if category else discord_channel
    if scope is None:
        raise ValueError(f"Channel {channel} has no category.")

    await scope.set_permissions(target=target, overwrite=overwrite)


async def update_player_list(bot) -> None:
    """Rewrite the pinned player-list message."""

    if not Serverdata.PLAYER_LIST_MESSAGE_ID:
        log(bot, "No player list message")
        return
    players = sorted(bot.session.players.values(),
                 key=lambda p: Serverdata.identifier_sorting_key(p.IDENTIFIER))
    
    channel = bot.get_channel(ChannelIDs.player_list.value)
    if channel is None:
        raise RuntimeError("Player list channel not in cache.")
    message = await channel.fetch_message(Serverdata.PLAYER_LIST_MESSAGE_ID)

    playerlist = "\n".join(map(str, players))
    alive = sum(p.ALIVE for p in players)

    content = (
        "# List of All Players\n"
        "*(players struck through are dead)*\n\n"
        f"{playerlist}\n\n"
        f"**Living Players**: {alive}/{len(players)}\n"
    )
    await message.edit(content=content)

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


# handles all redirects
async def handle_redirects(bot, message: disnake.Message):

    if message.channel.category.name.lower().split()[0] not in Serverdata.redirect_categories: return

    # handle all custom wiretaps
    for wiretap in bot.session.wiretaps:
        channelid : int = message.channel.id
        source : int = wiretap.source

        # anonymous vs named wiretaps
        name = wiretap.alias if wiretap.anonymous else message.author.name
        if channelid == source:
            await bot.get_channel(wiretap.destination).send(
                f"[{bot.get_channel(wiretap.source).name}] {name}: {message.content}"
            )

async def publish_vote_count(bot, public):
        if public == "True":
            channel = bot.get_channel(ChannelIDs.announcements.value)
        else:
            channel = bot.get_channel(ChannelIDs.log.value)
        counted_votes = count_votes(bot.session.current_phase)
        await channel.send("Vote Count Update:\n" + "\n".join([f"{x} was voted by {counted_votes[x]} player(s)" for x in counted_votes]))
        nonvoters = find_nonvoters(bot.session.current_phase)
        await channel.send("Nonvoters:\n" + ", ".join(nonvoters))