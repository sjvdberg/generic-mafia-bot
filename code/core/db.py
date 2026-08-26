import os, shelve
from datetime import datetime
import pymongo
from dotenv import load_dotenv
from game.player import Player
from core.state import GamePhase
from core.serverdata import Serverdata

load_dotenv()


_client = pymongo.MongoClient(os.getenv("DATABASE_CONNECTION"))["everything"]
database_votes = _client["votes"]
database_players = _client["players"]
database_actions = _client["actions"]

SAVE_PATH = os.path.join(os.path.dirname(__file__), "..", "savedata")

def save_players_to_database(session) -> int:
    """Snapshot the session to Mongo + shelve. Returns the UNIX timestamp used."""

    timestamp = int(datetime.now().timestamp())

    if session.players:
        database_players.insert_many([
            player.to_dict() | {"timestamp": timestamp}
            for player in session.players.values()
        ])

    with shelve.open(SAVE_PATH) as db:
        db["phase"] = session.state.name
        db["CURRENT_PHASE"] = session.current_phase
        db["wiretaps"] = session.wiretaps
        db["private_channels"] = session.private_channels
        db["timestamp"] = timestamp

    return timestamp

#used to save players before game start
def save_player_to_database(player) -> int:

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
    
# reads the player data for all players from the database at a moment in time
def load_players_from_database(session, timestamp: int = -1) -> bool:
    """Restore a snapshot into `session`. Returns True if anything was loaded."""

    if timestamp == -1:
        with shelve.open(SAVE_PATH) as db:
            timestamp = db.get("timestamp", -1)
            if timestamp == -1:
                print("No saved state found.")
                return False

            phase_name = db.get("phase", GamePhase.IDLE.name)
            current_phase = db.get("CURRENT_PHASE", 0)
            wiretaps = db.get("wiretaps", [])
            private_channels = db.get("private_channels", [])
    else:
        phase_name = None  # explicit timestamp: only restore players

    docs = list(database_players.find({"timestamp": timestamp}))
    if not docs:
        print(f"No player data for timestamp {timestamp}; session left untouched.")
        return False

    players = sorted(
        (Player.from_dict(d) for d in docs),
        key=lambda p: Serverdata.identifier_sorting_key(p.IDENTIFIER),
    )

    # only mutate the session once everything above has succeeded
    session.players = {p.IDENTIFIER: p for p in players}
    if phase_name is not None:
        session.state = GamePhase[phase_name]
        session.current_phase = current_phase
        session.wiretaps = wiretaps
        session.private_channels = private_channels

    print(f"Restored {len(players)} players from timestamp {timestamp}.")
    return True

def del_player(identifier):
    database_players.delete_one({"identifier": identifier, "timestamp": 0})
def delete_players():
    database_players.drop()

def delete_player_data():
        # deletes every record in the database
        database_players.delete_many({})
        database_votes.delete_many({})
        database_actions.delete_many({})

def clear_votes(phase: int | None = None) -> int:
    query = {} if phase is None else {"phase": phase}
    return database_votes.delete_many(query).deleted_count

def get_votes(phase : int):
    all_votes = database_votes.find({"phase": phase})
    return all_votes

def get_voted_players(phase : int):
    all_voted = [item["target"] for item in database_votes.find({"phase": phase})]
    return all_voted

def get_voters(phase : int):
    all_voters = [item["submitter"] for item in database_votes.find({"phase": phase})]
    return all_voters

def remove_recorded_vote(submitter: str, phase: int) -> int:
    result = database_votes.delete_many({"submitter": submitter, "phase": phase})
    return result.deleted_count

def check_vote(submitter: str, phase : int):
    previous_action = database_votes.find_one({
                    "submitter": submitter,
                    "phase": phase
                })
    return previous_action

# records an instance of submitter voting for target in the database, given the identifier of both
def record_vote(phase, submitter: str, target: str):

    # finds any previous votes the submitter has locked in the database for this phase (this returns None appropriately) 
    previous_vote = database_votes.find_one({
        "submitter": submitter,
        "phase": phase
        })

    # if there isn't a previous vote, insert a vote with the current data
    if previous_vote is None:
        database_votes.insert_one({
            "submitter": submitter,
            "target": target,
            "phase": phase,
            "time": datetime.now()
        })
        return
    
    # if there is, update the database entry accordingly (new target, updated time)
    database_votes.update_one(
        {
            "submitter": submitter,
            "phase": phase
        },
        {
            "$set": {"target": target},
            "$currentDate": {"time": True}
        }
    )


def count_votes(session, phase : int = -1):
        # default value is -1, use current_phase value if so

        if phase == -1: phase = session.current_phase
        all_voted = get_voted_players(phase)
        counted_votes = {vote : all_voted.count(vote) for vote in set(all_voted)}
        return dict(sorted(counted_votes.items(), key= lambda x:x[1], reverse=True))

def find_nonvoters(session, phase: int = -1):
    # default value is -1, use current_phase value if so
    if phase == -1: phase = session.current_phase
    all_voters = get_voters(phase)
    return [player.IDENTIFIER for player in session.players.values() if not player.IDENTIFIER in all_voters and player.ALIVE]