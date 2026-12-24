"""Kun band bo'lsa video keyingi bo'sh kunga suriladi. python test_upload.py"""
import upload
class Y:
    def __init__(s, v): s.v = v; s.o = None
    def channels(s): s.k = "c"; return s
    def playlistItems(s): s.k = "p"; return s
    def videos(s): s.k = "v"; return s
    def list(s, **k): return s
    def execute(s): return dict(c=dict(items=[dict(contentDetails=dict(relatedPlaylists=dict(uploads="U")))]), p=dict(items=[dict(contentDetails=dict(videoId=str(i))) for i in range(len(s.v))]), v=dict(items=[dict(status=dict(publishAt=t, uploadStatus="processed") if t else {}) for t in s.v]))[s.k]
assert upload.bosh_kun(Y([]), "2026-12-25T02:00:00Z") == "2026-12-25T02:00:00Z"
assert upload.bosh_kun(Y(["2026-12-25T02:00:00Z", None, "2026-12-26T09:00:00Z"]), "2026-12-25T02:00:00Z") == "2026-12-27T02:00:00Z"
import httplib2; from google.auth.exceptions import TransportError
class R:
    x = [TransportError("dns"), httplib2.ServerNotFoundError("dns"), OSError("uzildi"), (None, None), (None, dict(id="V"))]
    def videos(s): return s
    def insert(s, **k): return s
    def next_chunk(s, **k):
        v = s.x.pop(0)
        if isinstance(v, Exception): raise v
        return v
upload.time.sleep = lambda n: None
assert upload.put(R(), __file__, "t", "d", [], "en", "28") == "V"
print("OK")
