# fill_cards tekshiruvi: python test_media.py
from media import fill_cards
C = lambda i: [{"kind": "card", "id": f"card{i}"}]; V = lambda i: [{"kind": "video", "id": f"v{i}"}]
res = {str(i): V(i) if i % 5 == 0 else C(i) for i in range(100)}
assert fill_cards(res) == 80
ids = [res[str(i)][0]["id"] for i in range(100)]
assert not any(x.startswith("card") for x in ids) and all(a != b for a, b in zip(ids, ids[1:])) and len(set(ids)) == 20
assert max(ids.count(x) for x in set(ids)) <= 8, "bitta klip juda ko'p takrorlandi"
try: fill_cards({"0": C(0)}); assert 0
except RuntimeError: pass
print("OK")
