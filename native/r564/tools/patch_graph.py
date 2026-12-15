"""Mondstadt entrances: move the wind-dragon arena and the Anemo Hypostasis off the city road.

Evidence (design/world/editor-snapshot.json, encounters.json at lab main da3cc8b8):
- teyvat:3 (mond-road) has six authored edges; none leads to the weekly arena or a hypostasis.
- MONROUTE-E-24-7111 joins the ruined tower's upper level to sites-hunt-7111, and the lab's story graph
  already carries "中央塔の上段から風龍の空域へ" from sites-hunt-7111 (commit 590b3a3f).
- world8-MON-043 (無相の風) is anchored to teyvat:8 = mond-wp-8 (official point 2:5986).
"""
import json
import sys


def patch(graph):
    nodes = {n['id']: n for n in graph['nodes']}
    log = []

    def drop(node, to):
        before = len(nodes[node]['exits'])
        nodes[node]['exits'] = [e for e in nodes[node]['exits'] if e['to'] != to]
        assert len(nodes[node]['exits']) == before - 1, (node, to)
        log.append(f'remove {node} -> {to}')

    def add(node, edge):
        assert all(e['to'] != edge['to'] for e in nodes[node]['exits']), (node, edge['to'])
        for e in nodes[node]['exits']:
            assert abs(e['x'] - edge['x']) >= 150 or e.get('y', 480) != edge.get('y', 480), (node, e, edge)
        ground = [p for p in nodes[node]['platforms']
                  if p['y'] == edge.get('y', 480) and p['x'] <= edge['x'] <= p['x'] + p['w']]
        assert ground, (node, edge)
        nodes[node]['exits'].append(edge)
        log.append(f"add {node} -> {edge['to']} x={edge['x']}")

    # Wind-dragon arena: only reachable from the ruined tower.
    drop('mond-road', 'dvalin-sky-arena')
    drop('dvalin-sky-arena', 'mond-road')
    add('dvalin-sky-arena', {'to': 'sites-hunt-7111', 'x': 795, 'arrivalX': 2590, 'arrivalY': 480,
                             'rideLabel': '風龍廃墟・中央塔周辺へ戻る'})
    add('sites-hunt-7111', {'to': 'dvalin-sky-arena', 'x': 2590, 'arrivalX': 772, 'arrivalY': 480,
                            'rideLabel': '中央塔の上段から風龍の空域へ'})
    # Anemo Hypostasis: entrance on the Stormbearer Mountains waypoint field.
    drop('mond-road', 'anemo-approach')
    drop('anemo-approach', 'mond-road')
    nodes['anemo-approach']['exits'].insert(0, {'to': 'mond-wp-8', 'x': 60, 'arrivalX': 760, 'arrivalY': 480,
                                               'rideLabel': '望風山地の岩棚へ戻る'})
    log.append('add anemo-approach -> mond-wp-8 x=60')
    add('mond-wp-8', {'to': 'anemo-approach', 'x': 760, 'arrivalX': 60, 'arrivalY': 480,
                      'rideLabel': '岩棚の奥から無相の風へ'})

    # Tunigi Hollow lies in the north-west desert (official points 2:46513..46530): no door from the
    # rainforest road. It stays reachable through sum-wp-46517 and the desert road sum-wp-41834 -> 46515.
    drop('sumeru-field', 'tunigi-camp')
    drop('tunigi-camp', 'sumeru-field')

    # The provisional Nod-Krai special area is closed: no door in, no door out. Its places and its
    # requests stay in the tables (other scripts name them) but can no longer be reached or offered.
    drop('nod-field', 'nod-special-camp')
    drop('nod-special-camp', 'nod-field')
    drop('nod-quiet-rim', 'nod-town')

    quests = {q['id']: q for q in graph['quests']}
    q = quests['dvalin-weekly-commission']
    old = '南の街道から風龍の空域へ。'
    assert q['note'].startswith(old)
    q['note'] = '風龍廃墟・中央塔周辺の東端から風龍の空域へ。' + q['note'][len(old):]
    log.append('quest note dvalin-weekly-commission')
    q = quests['anemo-commission']
    assert q['note'] == '風鳴りの広場、または本編入口の挑戦碑での討伐が対象。'
    q['note'] = '望風山地の岩棚の奥にある風鳴りの広場、または挑戦入口の挑戦碑での討伐が対象。'
    log.append('quest note anemo-commission')
    return log


if __name__ == '__main__':
    graph = json.load(open(sys.argv[1], encoding='utf-8'))
    for line in patch(graph):
        print(line)
    json.dump(graph, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
