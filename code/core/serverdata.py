from enum import Enum
from datetime import time



class Serverdata:

    enabled_cogs = ["admin", "signups", "setup", "gameplay", "voting", "game_specific"]
    create_playerchannels = True
    reset_channels = False
    indiv_perms = False

    PLAYER_LIST_MESSAGE_ID = 1553891267790901298
    SERVER_ID = 1552063867851513927
    num_players = 30

    #Timestamps for the daily phase reminder and phase change start
    times_reminder          = time(hour=14, minute=30)
    times_phasechange_start = time(hour=20, minute=30)
    times_phasechange_end   = time(hour=0, minute=0)
    use_loop = True
    end_phase_on_loop = False

    identifier_sorting_key = lambda x: int(x, base=36)
    
    command_categories = (
    # First word of category
        "host",
        "player",
        "mafia",
        "out"
    )
    redirect_categories = (
    # First word of category
        "private",
        "dead",
        "mafia"
    )

class ChannelIDs(Enum):
    log = 1552063869290025140

    announcements = 1552063868291784803
    rules = 1552063868291784796
    player_list = 1552063868291784801
    setup = 1552063868291784797
    questions = 1552063868472262678

    out_of_game = 1552063868472262676
    public_memes = 1552063868472262679
    spectator_chat = 1552063868799426723
    spectator_memes = 1552063868799426724
    waitlist_chat = 1552063868799426725

    dead_chat = 1552063868627324947
    dead_memes = 1552063868799426721
    
    public_chat = 1552063868472262683
    important_info = 1552063868472262685 

    mafia_chat = 1552063868627324939
    mafia_info = 1552063868627324941
    mafia_memes = 1552063868627324942
    mafia_results = 1552063868627324944
    mafia_wiretap = 1552063868627324943

    # base chat used to create other private chats with
    private_chat_base = 1552063868799426727

class CategoryIDs(Enum):
    host = 1552063869290025138
    rules = 1552063867855569059
    out_of_game = 1552063868291784804
    alive_channels = 1552063868472262682
    dead_channels = 1552063868627324946
    mafia = 1552063868627324938
    player_channels = 1552063868946223177
    private_chats = 1552063868799426726 


class RoleIDs(Enum):
    host = 1552063867855569058
    alive = 1552063867855569057
    dead = 1552063867855569056
    spectator = 1552063867851513936
    waitlist = 1552063867851513935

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