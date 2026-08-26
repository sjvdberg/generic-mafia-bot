from enum import Enum, auto
from dataclasses import dataclass, field
from game.player import Player

class GamePhase(Enum):
    IDLE = auto()
    SIGNUPS = auto()
    SETUP = auto()
    IN_GAME = auto()

class TimeOfDay(Enum):
    DAY = auto()
    NIGHT = auto()

@dataclass
class GameSession:
    state: GamePhase = GamePhase.IDLE
    players: dict[str, Player] = field(default_factory=dict)
    time: TimeOfDay = TimeOfDay.NIGHT
    current_phase: int = 0
    private_channels: dict = field(default_factory=dict)
    wiretaps: list = field(default_factory=list)
    PLAYER_LIST_MESSAGE_ID : int = 0

    def advance(self) -> None:
            self.current_phase += 1


    def time(self) -> TimeOfDay:
        return TimeOfDay.DAY if self.current_phase % 2 else TimeOfDay.NIGHT

    # gets a phase identifier (eg. Day 0 or N2) from a phase number - long is the difference between Day 0 and D0
    def get_phase_identifier(self, long: bool = True, offset : int = 0):
        if long: return ("Night ", "Day ")[(self.current_phase + offset) % 2] + str((self.current_phase + offset+1) // 2)
        return f"{'ND'[(self.current_phase + offset) % 2]}{(self.current_phase + offset+1) // 2}"
    # whatever else the game needs