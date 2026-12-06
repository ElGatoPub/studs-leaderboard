# Studs leaderboard

Each streamer runs a small script that reads the stud counter on their screen and sends their gains to a shared leaderboard. You add the leaderboard to OBS as a Browser Source.

## 1. Host the leaderboard (once, by you)

The server is one file with no dependencies (`server.py`), and it serves the overlay too.

**Easiest: Render.com (free)**
1. Put this folder in a GitHub repo.
2. On Render, create a new Web Service from the repo.
3. Build command: leave blank. Start command: `python server.py`
4. Add an environment variable `EVENT_KEY` with a password of your choice (share it with the streamers).
5. Your address will look like `https://your-app.onrender.com`.

(To test on your own PC first: `EVENT_KEY=mykey python server.py`, then open http://localhost:8000.)

## 2. OBS overlay (each streamer)

Add a **Browser Source** with this address, size 400 x 500, and nothing else needed:

    https://your-app.onrender.com/?view=total

Options you can add to the address:
- `?view=1` or `?view=2` shows one day only; `?view=total` adds both days
- `&top=5` shows only the top 5
- `&me=Ava` outlines that streamer's row

## 3. Stud counter script (each streamer)

1. Install Python 3.10+ from python.org (tick "Add to PATH").
2. In this folder, run: `pip install -r requirements.txt`
3. Run `python studs.py`. First time it asks for your name, the leaderboard address, the event key, and has you drag a box around the stud number on screen.
4. Run `python studs.py --test` while playing. It should print your current studs. It also prints the active window title; the script only counts while that title contains "pirates" (edit `window_hint` in `config.json` if your game's window title differs, or set it to `""` to turn the check off).
5. At the start of the 3-hour block, run `python studs.py` and enter the day (1 or 2). It stops by itself after 3 hours and posts the final score.

If the script crashes or you restart it mid-block, it offers to resume.

### Streaming from a console through a capture card
The script reads pixels on the PC's screen, so the console video has to be visible there:
1. In OBS, right-click the capture card source and choose **Fullscreen Projector (Source)** on a second monitor. This is the most reliable option. With one monitor, use **Windowed Projector (Source)** instead and leave it uncovered and un-resized while playing.
2. Run `python studs.py --setup`, answer `card` when asked where the game runs, pick the monitor showing the projector, and drag the box around the stud number.
3. The "pirates" window check is switched off for capture cards (there's no game window to check), so only start the script when the block begins and don't switch the console to another game during the 3 hours.

## How scoring works
- Your first reading is the starting point. Only increases count.
- Spending studs or reloading a save lowers the number but never subtracts from your score.
- Reading other games, or being outside the game window, adds nothing.
