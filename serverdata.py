from enum import Enum
from datetime import time

identifier_sorting_key = lambda x: int(x, base=36)

indiv_perms = False

class Serverdata:

    create_playerchannels = True
    reset_channels = True
    bot_id = 'REMOVED'
    database_connection = "mongodb+srv://Blacawi:F2NbwN7zDnAELHGF@blacawi.dmqbhym.mongodb.net/"


    SERVER_ID = 0
    PLAYER_LIST_MESSAGE_ID = 0
    num_players = 30

    #Timestamps for the daily phase reminder and phase change start
    times_reminder          = time(hour=19, minute=30)
    times_phasechange_start = time(hour=19, minute=32)
    times_phasechange_end   = time(hour=19, minute=35)
    use_loop = True
    end_phase_on_loop = False
    
    command_categories = (
    # First word of category
        "host",
        "player",
        "mafia"
    )
    redirect_categories = (
    # First word of category
        "private",
        "dead"
    )

class ChannelIDs(Enum):
    log = 1419493383801405549

    announcements = 1419493382023024776
    rules = 1419493382023024772
    player_list = 1419493382023024774
    setup = 1419493382023024773
    questions = 1419493382023024775

    out_of_game = 1419493382023024780
    public_memes = 1419493382421741581
    spectator_chat = 1419493382656491544
    spectator_memes = 1419493382656491545
    waitlist_chat = 1484254921468416114

    dead_chat = 1419493382656491541
    dead_memes = 1419493382656491542
    
    public_chat = 1419493382421741584
    important_info = 1419493382421741585 

    mafia_chat = 1419493382421741587
    mafia_info = 1419493382421741588
    mafia_memes = 1419493382421741589
    mafia_results = 1453125998227886146

    # base chat used to create other private chats with
    private_chat_base = 1493696546062209106

class CategoryIDs(Enum):
    host = 1419493383801405547
    rules = 1419493382023024771
    out_of_game = 1419493382023024777
    alive_channels = 1419493382421741583
    dead_channels = 1419493382656491540
    mafia = 1419493382421741586
    player_channels = 1419493382656491546
    private_chats = 1453121914233950338 


class RoleIDs(Enum):
    host = 1419493381452861593
    alive = 1419493381452861592
    dead = 1419493381452861591
    spectator = 1419493381096341593
    waitlist = 1419493381096341592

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