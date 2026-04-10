# Multi-Game Discord Verification Bot

A Discord verification bot for Roblox, Mobile Legends, and other games.
This bot uses a **submission + staff approval** system so it can work for almost any game.

## Features
- Slash command `/verifypanel`
- Dropdown menu for game selection
- Modal submission for username / ID / proof link
- Staff approve / deny buttons
- Gives a verified role after approval
- Works on Railway
- GitHub-ready structure

## Commands
- `/verifypanel` — send verification panel in current channel
- `/resendpanel` — send panel to your configured verify channel
- `/verifyme` — check your own verification status

## Files
- `bot.py` — main bot file
- `requirements.txt` — Python dependencies
- `.env.example` — environment variable example
- `Procfile` — Railway process file

## Railway Setup
1. Upload this repo to GitHub.
2. Create a new Railway project.
3. Choose **Deploy from GitHub Repo**.
4. Select this repo.
5. Add these variables in Railway:
   - `DISCORD_TOKEN`
   - `GUILD_ID`
   - `VERIFIED_ROLE_ID`
   - `STAFF_ROLE_ID`
   - `VERIFY_CHANNEL_ID`
   - `LOG_CHANNEL_ID`
   - `DATA_DIR=./data`
6. Start command if needed: `python bot.py`
7. Deploy.

## Important
Local JSON storage can be lost if your service redeploys or restarts unless you attach persistent storage on Railway.
For better persistence, use a Railway Volume mounted to `/app/data` and set `DATA_DIR=/app/data`.

## Discord Permissions Needed
- Manage Roles
- Send Messages
- Use Slash Commands
- View Channels

Also make sure the bot role is **higher** than the verified role.

## Notes
This is **not full automatic game ownership verification** for every game.
It is a universal verification flow based on username / ID / proof + staff approval.
For Roblox, you can later extend this with Roblox API checks or a Roblox group check.
