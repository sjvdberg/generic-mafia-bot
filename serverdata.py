from enum import Enum

identifier_sorting_key = lambda x: int(x, base=36)

indiv_perms = False

class Serverdata:

    bot_id = ''
    SERVER_ID = 1445555406456750092
    PLAYER_LIST_MESSAGE_ID = 1453144515803222046

    redirect_categories = ["private", "dead", "melbourne"]
    database_connection = ""
    accepts_commands = (
    # First word of category
        "host",
        "player",
        "mafia"
    )
    redirects_possible = (
    # First word of category
        "private",
        "dead",
        "melbourne"
    )

class ChannelIDs(Enum):
    log = 1445555411792035948

    announcements = 1445555407933145150
    rules = 1445555407400599573
    player_list = 1445555407400599575
    setup = 1445555407400599574
    questions = 1445555408537387138

    out_of_game = 1445555407933145156
    public_memes = 1445555408537387139
    spectator_chat = 1445555409740890235
    spectator_memes = 1445555409740890236
    waitlist_chat = 1389270848027889925

    dead_chat = 1445555409740890232
    dead_memes = 1445555409740890233
    
    public_chat = 1445555408537387141
    important_info = 1445555409195896974 

    mafia_chat = 1445555409195896976
    mafia_info = 1445555409195896977
    mafia_memes = 1445555409195896978
    mafia_results = 1453125998227886146
    wiretap_receiver = 1453126586839859200

    private_chat_base = 1453367826814341163

class CategoryIDs(Enum):
    host = 1445555411792035946
    rules = 1445555407400599572
    out_of_game = 1445555407933145151
    alive_channels = 1445555408537387140
    dead_channels = 1445555409195896980
    mafia = 1445555409195896975
    player_channels = 1453121731387723847
    private_chats = 1453121914233950338 


class RoleIDs(Enum):
    host = 1445555406842888235
    alive = 1445555406842888234
    dead = 1445555406842888233
    spectator = 1445555406456750099
    waitlist = 1445555406456750098


alignment_by_role = {
    "rich bully": 0,
    "conspicuously santa shaped person" : 0,
    "door-to-door salesman" : 0,
    "radio fanatic" : 0,
    "workshop helper" : 0,
    "cheerful chatterbox" : 0,
    "santas elf" : 0,
    "compulsive perfectionist" : 0,
    "present duplicator" : 0,
    "mall guard" : 0,

    "toy seller" : 1,
    "corrupted cop" : 1,
    "chatty neighbour" : 1,
    "birthday person" : 1,

    "entitled kid" : 2,
    "frosty the snowman" : 2,
    "tbd" : 2,
    "satan claus" : 2
}


help_command_text_global = """
# Bot Commands - General
- `>vote [player]` (use during the day to vote to lynch a player)"""

help_command_text_hackers = """"""

help_command_text_me = """
# Bot Commands - Game Progression
- `>manual_reminder` (use to manually trigger the phase reminder)
- `>manual_night_end` (use to manually trigger the end of phase)
- `>manual_phasechange` (use to manually trigger the start of the next phase)
- `>toggleloop` (use to control whether phases shift automatically)

# Bot Commands - Viewing Data
- `>export` (use to export the current player data to disk)
- `>import [timestamp]` (use to import the player data as of timestamp)
- `>deleteall` (use to wipe the database clean)
- `>change_data [id] [property] [data]` (use to edit entries in a database)
- `>view_player [id]` (use to view a player's data)
- `>view_actions` (use to view all actions and votes this phase)  -REMOVED
- `>view_global` (use to view the game state as of now)

# Bot Commands - General Administration
- `>say [text]` (use to make the bot repeat what you say)
- `>execute [code]` (use to execute code at will)
- `>shutdown` (use to shut down the bot)
"""