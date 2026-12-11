"""Pose filenames and authored attachment points for the Stygian encounters."""
import json


def read(root, path):
    return json.loads((root/path).read_bytes())


def stygian_parts(root):
    def facings(pattern):
        return {side: pattern.format(side=side) for side in ('left','right')}
    beidou = read(root,'assets/beidou-stygian-generation-v1.json')['poses']
    farka = read(root,'content/farka-idle-layers.json')
    return {
        'Beidou': {'guard': {side:pose['encoding'] for side,pose in beidou.items()}},
        # The nine order-46 ice-sword drawings of the redrawn Capitano carry every scene: the idle is the
        # reference, the entrance, the cards, the phase change and the defeat use the same sheet, and the
        # sword is part of each drawing (tools/build_stygian_capitano_poses.py).
        'Capitano': {kind:facings(f'capitano-{kind}-{{side}}-sprites-v1.json')
                     for kind in ('idle','cleave','upswing','dash','plant','raise','upright','level','stagger')},
        'Xbalanque': {kind:facings(f'xbalanque-{kind}-{{side}}-sprites-v1.json')
                      for kind in ('idle','guard','punch')},
        # Idle plus the seven order-36 key poses (tools/build_stygian_rerir_poses.py).
        'Rerir': {kind:facings(f'rerir-{kind}-{{side}}-sprites-v1.json')
                  for kind in ('idle','claw-raise','claw-strike','kick','lunge','spear','slam','orb')},
        # The nine order-47 drawings of the redrawn Ronova (tools/build_stygian_ronova_poses.py): the idle is
        # the reference and the red wings are drawn on her back, so no separate wing layer is loaded.
        'Ronova': {kind:facings(f'ronova-{kind}-{{side}}-sprites-v1.json')
                   for kind in ('idle','palm-down','sweep','floor-cut','point','open','close','float','kneel')},
        'Farka': {side:layer['body'] for side,layer in farka['facings'].items()} | {'sword':farka['sword']['file']},
    }


def stygian_overrides(root):
    """Apply the battle-specific scale and grip to the packed battle copies."""
    out = {}
    for pose in read(root,'assets/beidou-stygian-generation-v1.json')['poses'].values():
        filename = pose['encoding']
        crown,_,sole = pose['crownChinSoleY']
        height = read(root,'assets/'+filename)['box'][3]
        out[filename] = {'heightScale':height/(sole-crown)}
    sword = read(root,'content/farka-idle-layers.json')['sword']
    x,y,w,h = read(root,'assets/'+sword['file'])['box']
    gx,gy = sword['grip']
    out[sword['file']] = {'anchorX':(gx-x)/w, 'anchorY':(gy-y)/h}
    return out
