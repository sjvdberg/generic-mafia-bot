class Player:

    def __init__(
        self,
        identifier: str = "",
        nickname: str = "",
        discord_id: int = 0,
        bound_channel: int = 0,
        alive: bool = True,
        rolename: str = "",
        notes: str = "",
        log: str = "",
    ) -> None:
        self.IDENTIFIER = identifier
        self.NICKNAME = nickname
        self.DISCORD_ID = discord_id
        self.BOUND_CHANNEL = bound_channel
        self.ALIVE = alive
        self.ROLENAME = rolename
        self.NOTES = notes
        self.LOG = log

    # --- constructors -------------------------------------------------

    @classmethod
    def from_datastring(cls, data: str) -> "Player":
        """Parse a line from playerdata.txt."""
        parts = data.split(" | ", 7)
        if len(parts) != 8:
            raise ValueError(f"Expected 8 fields, got {len(parts)}: {data!r}")
        return cls(
            identifier=parts[0],
            nickname=parts[1],
            discord_id=int(parts[2]),
            bound_channel=int(parts[3]),
            alive=parts[4].strip().lower() == "true",
            rolename=parts[5],
            notes=parts[6].strip(),
            log=parts[7].strip(),
        )

    @classmethod
    def from_dict(cls, d: dict) -> "Player":
        return cls(
            identifier=d["identifier"],
            nickname=d["nickname"],
            discord_id=d["discord_id"],
            bound_channel=d["bound_channel"],
            alive=d["alive"],
            rolename=d["rolename"],
            notes=d["notes"],
            log=d["log"],
        )

    # --- serialization ------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "identifier": self.IDENTIFIER,
            "nickname": self.NICKNAME,
            "discord_id": self.DISCORD_ID,
            "bound_channel": self.BOUND_CHANNEL,
            "alive": self.ALIVE,
            "rolename": self.ROLENAME,
            "notes": self.NOTES,
            "log": self.LOG,
        }

    # --- dunders ------------------------------------------------------

    def __repr__(self) -> str:
        s = "" if self.ALIVE else "~~"
        return f"{s}`{self.IDENTIFIER}` - <@{self.DISCORD_ID}>{s} {self.NOTES}"

    def __eq__(self, other) -> bool:
        return isinstance(other, Player) and other.DISCORD_ID == self.DISCORD_ID

    def __hash__(self) -> int:
        return hash(self.DISCORD_ID)