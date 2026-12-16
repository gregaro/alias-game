"""run_scheduled.py — run the same episode several times a day, hands-off.

    .venv/bin/python code/scorer/run_scheduled.py --at 14:00 --at 18:00 --at 22:00
    .venv/bin/python code/scorer/run_scheduled.py --at 14:00 --dry-run

For each time T (local clock; the host video starts at T):
  T-announce  create an UNLISTED broadcast bound to the stream key, print the
              link (share it where viewers will find it)
  T-lead      overlay 'starting soon' countdown, OBS starts streaming
  T-20s       scorer starts for THIS broadcast and arms
  T           OBS restarts the avatar Media Source; we sync the scorer
  after       scorer finishes; stop OBS stream, end the broadcast, set its
              privacy (--after-privacy, default private), reset the overlay

Needs on the Pi: overlay server running (code/overlay/server.py). On the Mac:
OBS open with its WebSocket enabled, the stream key set to the channel's
persistent stream, and the same OBS_* settings in .env as obs_sync.py. Do NOT
run obs_sync.py alongside — this script syncs the scorer itself.

Each run is its own broadcast, chat and leaderboard; logs are per run already.
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta

import obsws_python as obs
from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # code/, for episode.py
import episode
import broadcast
import obs_sync
from youtube_auth import get_credentials, get_service

load_dotenv(os.path.join(HERE, "../../.env"))
BASE = f"http://127.0.0.1:{os.environ.get('PORT', 8080)}"
RESTART = "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_RESTART"
STOP = "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_STOP"


def say(msg):
    print(f"{datetime.now():%H:%M:%S}  {msg}", flush=True)


def http(path, method="GET"):
    req = urllib.request.Request(BASE + path, data=b"" if method == "POST" else None,
                                 method=method)
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read() or b"{}")


def scorer_status():
    try:
        return http("/api/status")["scorer"].get("status")
    except OSError:
        return None


WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def expand(spec, days, now):
    """One --at spec -> the datetimes it means.
      HH:MM            every day for the next `days` days (today included)
      Mon 18:00        that weekday, in the next `days` days
      2026-12-16 18:00 that exact date
    """
    parts = spec.split()
    hhmm = parts[-1]
    h, m = map(int, hhmm.split(":"))
    at = lambda d: d.replace(hour=h, minute=m, second=0, microsecond=0)
    if len(parts) == 2 and parts[0][:3].lower() in WEEKDAYS:
        wd = WEEKDAYS.index(parts[0][:3].lower())
        return [at(now + timedelta(days=i)) for i in range(days)
                if (now + timedelta(days=i)).weekday() == wd]
    if len(parts) == 2:
        d = datetime.strptime(parts[0], "%Y-%m-%d")
        return [at(d)]
    return [at(now + timedelta(days=i)) for i in range(days)]


def sleep_until(t):
    while (left := (t - datetime.now()).total_seconds()) > 0:
        time.sleep(min(left, 5))


def review(name):
    """Print + save review_log's verdict for the newest log of this episode,
    so each run's missing spellings are on record without a manual step."""
    logs = sorted(glob.glob(os.path.join(HERE, "..", "logs", name, "*.jsonl")))
    if not logs:
        return
    out = subprocess.run([sys.executable, os.path.join(HERE, "review_log.py"), logs[-1]],
                         capture_output=True, text=True).stdout
    with open(logs[-1].replace(".jsonl", ".review.txt"), "w") as f:
        f.write(out)
    print(out, flush=True)


def ensure_custom_rtmp(ob):
    """OBS's built-in 'YouTube - RTMPS' service pops a 'select broadcast' dialog
    on Start Streaming that no WebSocket call can click, so StartStream is
    accepted and nothing happens. We bind the broadcast through the API
    ourselves, so the plain Custom service (same server + key) is all we need."""
    v = ob.get_stream_service_settings()
    if v.stream_service_type == "rtmp_custom":
        return
    st = v.stream_service_settings
    ob.set_stream_service_settings("rtmp_custom", {
        "server": st.get("server") or "rtmps://a.rtmps.youtube.com:443/live2",
        "key": st.get("key", ""), "use_auth": False})
    say("OBS stream service switched to Custom RTMP (no broadcast dialog).")


def one_run(args, cfg, name, start, service):
    lead = timedelta(minutes=args.lead)
    title = f"{args.title} — {start:%H:%M}"
    sleep_until(start - timedelta(minutes=args.announce))
    b = broadcast.create(service, title, start.astimezone().isoformat(),
                         args.privacy, args.stream_id)
    say(f"Broadcast {b['id']} ({args.privacy}) — share: {broadcast.link(b['id'])}")

    try:
        _run_body(args, cfg, name, start, service, b, lead)
    except Exception as e:
        # A crash mid-run must not leave OBS streaming and the broadcast live
        # into the next scheduled slot.
        say(f"RUN FAILED ({type(e).__name__}: {str(e)[:120]}) — cleaning up.")
        _cleanup(args, cfg, service, b)
        raise


def _cleanup(args, cfg, service, b):
    for fn in (lambda: obs.ReqClient(host=cfg["host"], port=cfg["port"],
                                     password=cfg["password"], timeout=5).stop_stream(),
               lambda: broadcast.end(service, b["id"]),
               lambda: http("/start/stop")):
        try:
            fn()
        except Exception as e:
            say(f"cleanup: {str(e)[:80]}")


def _run_body(args, cfg, name, start, service, b, lead):
    sleep_until(start - lead)
    http(f"/start/{args.lead:g}")                  # overlay 'starting soon' card
    ob = obs.ReqClient(host=cfg["host"], port=cfg["port"],
                       password=cfg["password"], timeout=5)
    ensure_custom_rtmp(ob)
    # A video left playing by an earlier or cancelled run would go out under
    # the countdown mid-episode; the restart at T is what starts it.
    ob.trigger_media_input_action(cfg["source"], STOP)
    ob.start_stream()
    # start_stream() returns before OBS connects, and a bad key fails silently.
    # Drive the broadcast live ourselves; abort the run if it never gets there.
    if not broadcast.go_live(service, b["id"], b["contentDetails"]["boundStreamId"]):
        active = ob.get_stream_status().output_active
        say(f"Broadcast never went live (OBS streaming: {active}; check the OBS "
            "stream key). Aborting this run.")
        if active:
            ob.stop_stream()
        http("/start/stop")
        return
    say("OBS streaming; broadcast is LIVE.")

    sleep_until(start - timedelta(seconds=20))
    scorer = subprocess.Popen(
        [sys.executable, os.path.join(HERE, "chat_scorer.py"),
         "--episode", name, "--broadcast-id", b["id"]],
        stdin=subprocess.DEVNULL)
    for _ in range(40):                            # wait for 'armed'
        if scorer_status() == "armed" or scorer.poll() is not None:
            break
        time.sleep(0.5)
    if scorer_status() != "armed":
        say("Scorer never armed — aborting this run.")
        scorer.terminate()
    else:
        sleep_until(start)
        ob.trigger_media_input_action(cfg["source"], RESTART)
        try:
            http("/api/sync", "POST")
            say("Video started, scorer synced.")
        except OSError as e:
            say(f"SYNC FAILED ({e}) — scorer stays armed; press START on /control.")
        scorer.wait()
        say("Scorer finished.")
        review(name)

    time.sleep(args.tail)                          # let the end card sit
    ob.stop_stream()
    try:
        broadcast.end(service, b["id"])
    except Exception as e:                         # auto-stop may have beaten us to it
        say(f"end: {str(e)[:80]}")
    if args.after_privacy != args.privacy:
        broadcast.set_privacy(service, b["id"], args.after_privacy)
    http("/start/stop")                            # overlay back to idle
    say(f"Run done; recording is now {args.after_privacy}.")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    episode.add_argument(p)
    p.add_argument("--at", action="append", required=True, metavar="SPEC",
                   help='local start of the host video; repeat per run. "18:00" '
                        '(daily over --days), "Mon 18:00", or "2026-12-16 18:00"')
    p.add_argument("--days", type=int, default=1,
                   help="spread bare HH:MM / weekday specs over this many days (7 = a week)")
    p.add_argument("--title", default="Alias Quiz")
    p.add_argument("--lead", type=float, default=5, help="minutes of countdown before the video")
    p.add_argument("--announce", type=float, default=30, help="minutes before start to create the broadcast and print its link")
    p.add_argument("--tail", type=float, default=30, help="seconds to hold after the scorer ends")
    p.add_argument("--privacy", choices=broadcast.PRIVACY, default="unlisted")
    p.add_argument("--after-privacy", choices=broadcast.PRIVACY, default="private")
    p.add_argument("--stream-id")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    name = episode.resolve_name(args.episode)
    episode.resolve(name)                          # fail loudly on an unknown name
    now = datetime.now()
    every = sorted({t for spec in args.at for t in expand(spec, args.days, now)})
    runs = [r for r in every if r > now + timedelta(minutes=args.lead)]
    skipped = len(every) - len(runs)
    print(f"Episode: {name}")
    for r in runs:
        print(f"  run {r:%a %d %b %H:%M}  (link out {r - timedelta(minutes=args.announce):%H:%M}, "
              f"countdown from {r - timedelta(minutes=args.lead):%H:%M})")
    if skipped:
        print(f"  ({skipped} time(s) skipped: already inside the lead window or past)")
    if not runs:
        sys.exit("Nothing to run.")
    if args.dry_run:
        return

    cfg = obs_sync.settings()
    if not cfg:
        sys.exit("Set OBS_HOST and OBS_SOURCE in .env (see obs_sync.py).")
    ok, msg = obs_sync.check(cfg)
    print(("OK  " if ok else "FAIL ") + msg)
    if not ok:
        sys.exit(1)
    try:
        http("/state")
    except OSError:
        sys.exit(f"Overlay server not reachable at {BASE} — start code/overlay/server.py.")
    http("/start/stop")                            # drop any leftover end card now, not at countdown time
    for r in runs:
        # Fresh credentials per run: the process may live for a week, and one
        # bad run (YouTube hiccup, OBS down) must not cancel the ones after it.
        try:
            one_run(args, cfg, name, r, get_service(get_credentials()))
        except Exception as e:
            say(f"Run at {r:%a %H:%M} FAILED ({type(e).__name__}: {str(e)[:100]}); "
                "continuing with the next slot.")


if __name__ == "__main__":
    main()
