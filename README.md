This repository contains the files needed to set up a discord bot for mafia as used within the community around the discord server Lendkaru's Flying circus and used in the games Underneath the Christmas Tree and The Arena.

The main thing needed to set up the bot for a game is to configure the serverdata.py and gamedata.py files. The serverdata.py file needs to be confifigured before signups are opened. The gamedata.py file can be changed until the game is actually started.
The serverdata.py file requires the following steps:
- Add the token of a discord bot as created on the discord website and added to a server.
- Add the token for a MongoDB database connection.
- Add the Server, Category, Channel and Role ids to the file.
- Add the first word of each category you want to allow commands from to command_categories
- Add the first word of each category you want to allow redirects from to redirect_categories. Categories included in command_categories do not need to be included.

The gamedata.py file requires the following to set up:
- Add a list of all roles in the game to alignment_by_role with their alignment represented as a number.
- Add a list of all players in the game to playerdata along with their role name


Once this setup is done the signup phase is done by doing the following:
- Get a way to run python
- Add the bot to your discord server.
- Run signup.py in python. Add the created player list id to serverdata.py. End the program.
- Save the files. Run signup.py again. This allows the signup command.
- Leave the program running during signups. Can be shut down and restarted later. If you want to clear the signups you need to set reset_channels in serverdata.py to True. This will remove all player channels and clear the signup list. Set this back to False after to prevent accidental clearing.
- Run playerchannels.py after gamedata.py has been set up. This will set up the final databases for the game and add the mafia to their chat.
- Run bot.py. This will finalize the setup and put the game in night 0 (with day 1 happening as soon as >phasechange is called the first time).

Once the above steps have been taken the bot is operational and can be ran with the available commands.

Feel free to contact me (Blacawi on discord) if you want any help with setting things up