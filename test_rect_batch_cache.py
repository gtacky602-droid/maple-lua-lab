"""Exercise the packed-frame protocol, including cold recovery and room migration."""
from test_coop_local import Client, lab


RENDER = {'render': 'rect', 'profile': 'rect', 'packRectArt': True}


def offered(frame):
    cache = frame['rectBatchCache']
    return {'scope': cache['scope'], 'known': [id for id in cache['ids'] if id]}


with lab() as url:
    host, guest = Client(url), Client(url)
    host.prepare(False)
    guest.prepare(False)
    plain = guest.frame(**RENDER)
    cold = guest.frame(**RENDER, rectBatchCache={})
    assert 'rectBatchCache' not in plain and plain['rectBatches'] == cold['rectBatches']
    assert plain['commands'] == cold['commands']
    assert len(cold['rectBatches']) == len(cold['rectBatchCache']['ids'])
    known = offered(cold)
    warm = guest.frame(**RENDER, rectBatchCache=known)
    cached = dict(zip(cold['rectBatchCache']['ids'], cold['rectBatches']))
    restored = [cached[id] if rows is None else rows for id, rows in
                zip(warm['rectBatchCache']['ids'], warm['rectBatches'])]
    assert any(rows is None for rows in warm['rectBatches'])
    assert restored == plain['rectBatches'] and warm['draws'] == plain['draws']
    assert warm['commands'] == plain['commands']
    wrong_scope = guest.frame(**RENDER, rectBatchCache={**known, 'scope': 'stale'})
    assert wrong_scope['rectBatches'] == plain['rectBatches']
    forgotten = guest.frame(**RENDER, rectBatchCache={**known, 'known': []})
    assert forgotten['rectBatches'] == plain['rectBatches']

    code = host.frame(['coop_create'])['coop']['code']
    shared = guest.frame(['coop_join:'+code], **RENDER, rectBatchCache=known)
    assert shared['coop']['shared'] and shared['rectBatchCache']['scope'] != known['scope']
    assert all(rows is not None for rows in shared['rectBatches'])
    # A normal request remains self-contained after cache use.
    fallback = guest.frame(**RENDER)
    assert 'rectBatchCache' not in fallback and all(rows is not None for rows in fallback['rectBatches'])

print('Packed frames, cache hits, browser reset, legacy frames, and Lua room migration passed.')
