"""broadcast.py — create and manage the day's YouTube live broadcasts.

Every run of the same episode is its own broadcast (own chat, own leaderboard),
all bound to ONE persistent stream key so OBS never has to change.

    python code/scorer/broadcast.py create --title "..." --start 2026-12-07T14:00
    python code/scorer/broadcast.py list
    python code/scorer/broadcast.py privacy <id> private
    python code/scorer/broadcast.py end <id>

`create` prints the broadcast id and watch link; hand the id to
`chat_scorer.py --broadcast-id`. Default privacy is UNLISTED: out of search and
off the channel page, but anyone with the link can watch and chat. (Private
means only invited accounts — nobody else could join a later run.)

Quota (approx, units): insert 50, bind 50, transition 50, list 1, update 50.
"""
from googleapiclient.errors import HttpError
import argparse
import sys
import time
from datetime import datetime, timezone

from youtube_auth import get_service

PRIVACY = ("public", "unlisted", "private")


def pick_stream(service, stream_id=None):
    """The persistent stream to bind to: the given id, else the only/first one."""
    items = service.liveStreams().list(part="id,snippet,cdn", mine=True).execute().get("items", [])
    if not items:
        sys.exit("No live stream on this channel. Create one in YouTube Studio "
                 "(Go live -> Stream) and point OBS at its key.")
    if stream_id:
        for s in items:
            if s["id"] == stream_id:
                return s
        sys.exit(f"No stream with id {stream_id}.")
    if len(items) > 1:
        print(f"Note: {len(items)} streams; using {items[0]['snippet']['title']!r}. "
              "Pass --stream-id to choose.")
    return items[0]


def create(service, title, start_iso=None, privacy="unlisted", stream_id=None,
           auto=True, description=""):
    """Insert a broadcast, bind it to the stream, return the API resource."""
    start = (datetime.fromisoformat(start_iso).astimezone(timezone.utc)
             if start_iso else datetime.now(timezone.utc))
    body = {
        "snippet": {"title": title, "description": description,
                    "scheduledStartTime": start.isoformat().replace("+00:00", "Z")},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
        # Auto start/stop: the broadcast goes live when OBS sends video and ends
        # when it stops, so no transition call per run.
        "contentDetails": {"enableAutoStart": auto, "enableAutoStop": auto},
    }
    # Latency is a CREATE-time setting. 'normal' (the default) plays ~20-30s
    # behind, so viewers answer after the scorer's window has closed — the
    # ep13 test marked correct answers 'late' for exactly that reason. Ask for
    # the fastest tier YouTube accepts; ultraLow is incompatible with DVR.
    b = None
    for latency, dvr in (("ultraLow", False), ("low", True), ("normal", True)):
        body["contentDetails"].update(latencyPreference=latency, enableDvr=dvr)
        try:
            b = service.liveBroadcasts().insert(
                part="snippet,status,contentDetails", body=body).execute()
            print(f"Broadcast latency: {latency}", flush=True)
            break
        except HttpError as e:
            print(f"latency {latency} refused ({str(e)[:80]})", flush=True)
    if b is None:
        raise RuntimeError("could not create the broadcast at any latency")
    stream = pick_stream(service, stream_id)
    return service.liveBroadcasts().bind(
        id=b["id"], part="id,snippet,status,contentDetails",
        streamId=stream["id"]).execute()


def get(service, broadcast_id):
    items = service.liveBroadcasts().list(
        part="id,snippet,status", id=broadcast_id).execute().get("items", [])
    return items[0] if items else None


def live_chat_id(service, broadcast_id):
    """liveChatId of THIS broadcast (None if unknown id)."""
    b = get(service, broadcast_id)
    return b["snippet"].get("liveChatId") if b else None


def set_privacy(service, broadcast_id, privacy):
    b = get(service, broadcast_id)
    if not b:
        sys.exit(f"No broadcast {broadcast_id}.")
    st = b["status"]
    st["privacyStatus"] = privacy
    return service.liveBroadcasts().update(
        part="id,status", body={"id": broadcast_id, "status": st}).execute()


def end(service, broadcast_id):
    return service.liveBroadcasts().transition(
        broadcastStatus="complete", id=broadcast_id, part="id,status").execute()


def _wait_state(service, broadcast_id, want, tries=30):
    for _ in range(tries):
        if get(service, broadcast_id)["status"]["lifeCycleStatus"] in want:
            return True
        time.sleep(2)
    return False


def _transition(service, broadcast_id, status):
    """Ask for a lifecycle state. YouTube can move the broadcast on its own
    (auto-start) between our read and our call, which answers 403
    'redundantTransition' — that is the state we wanted, not a failure."""
    try:
        service.liveBroadcasts().transition(
            broadcastStatus=status, id=broadcast_id, part="id,status").execute()
    except HttpError as e:
        if "redundantTransition" not in str(e):
            raise


def go_live(service, broadcast_id, stream_id):
    """Drive ready -> testing -> live ourselves. Auto-start proved unreliable
    (broadcast sat in 'ready' with the stream active and healthy), and with the
    monitor stream on, YouTube wants 'testing' before 'live'. Returns True once
    live. The stream must already be sending (streamStatus 'active')."""
    for _ in range(30):                       # stream has to be ingesting first
        st = service.liveStreams().list(part="status", id=stream_id).execute()
        if st["items"][0]["status"]["streamStatus"] == "active":
            break
        time.sleep(2)
    else:
        return False
    if get(service, broadcast_id)["status"]["lifeCycleStatus"] == "ready":
        _transition(service, broadcast_id, "testing")
        if not _wait_state(service, broadcast_id, ("testing", "live")):
            return False
    if get(service, broadcast_id)["status"]["lifeCycleStatus"] != "live":
        _transition(service, broadcast_id, "live")
    return _wait_state(service, broadcast_id, ("live",))


def link(broadcast_id):
    return f"https://www.youtube.com/watch?v={broadcast_id}"


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--title", required=True)
    c.add_argument("--start", help="local time ISO, e.g. 2026-12-07T14:00 (default: now)")
    c.add_argument("--privacy", choices=PRIVACY, default="unlisted")
    c.add_argument("--stream-id")
    c.add_argument("--no-auto", action="store_true", help="manual go-live/end")
    sub.add_parser("list")
    pr = sub.add_parser("privacy"); pr.add_argument("id"); pr.add_argument("value", choices=PRIVACY)
    e = sub.add_parser("end"); e.add_argument("id")
    a = p.parse_args()
    s = get_service()

    if a.cmd == "create":
        b = create(s, a.title, a.start, a.privacy, a.stream_id, not a.no_auto)
        print(f"Created {b['id']}  ({b['status']['privacyStatus']})\n{link(b['id'])}")
    elif a.cmd == "list":
        for st in ("upcoming", "active"):
            for b in s.liveBroadcasts().list(part="id,snippet,status",
                    broadcastStatus=st, broadcastType="all").execute().get("items", []):
                print(f"{st:9} {b['id']}  {b['status']['privacyStatus']:9} "
                      f"{b['snippet'].get('scheduledStartTime','')}  {b['snippet']['title']}")
    elif a.cmd == "privacy":
        set_privacy(s, a.id, a.value); print("ok")
    elif a.cmd == "end":
        end(s, a.id); print("ended")


if __name__ == "__main__":
    main()
