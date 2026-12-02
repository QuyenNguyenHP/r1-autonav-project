import json
import math
from pathlib import Path
from .results import GESTURES


def load_config(path):
    config=json.loads(Path(path).read_text())
    actions={int(key):value for key,value in config['actions'].items()}
    if not actions or not all(isinstance(name,str) and name for name in actions.values()): raise ValueError('Invalid action catalog')
    presets=config['presets']
    if not 1<=len(presets)<=4: raise ValueError('Need 1..4 presets')
    for preset in presets:
        for gesture,action in preset['mapping'].items():
            if gesture not in GESTURES or type(action) is not int or action not in actions: raise ValueError('Invalid gesture/action mapping')
    return actions,presets


def source_stamp(payload):
    stamp=payload.get('header',{}).get('stamp')
    if not isinstance(stamp,dict): return None
    sec,nano=stamp.get('sec'),stamp.get('nanosec')
    if type(sec) is not int or type(nano) is not int or not 0<=nano<1_000_000_000: return None
    return sec+nano*1e-9


def fresh_gesture(payload,now,max_age=.5,threshold=.6):
    stamp=source_stamp(payload)
    score=payload.get('confidence',0.)
    return (stamp is not None and 0<=now-stamp<=max_age and payload.get('status')=='TRACKING'
            and payload.get('gesture') in GESTURES and isinstance(score,(int,float)) and math.isfinite(score) and score>=threshold)


def collect_actions(value,output):
    if isinstance(value,dict):
        if 'id' in value and 'name' in value:
            try: output[int(value['id'])]=str(value['name'])
            except (TypeError,ValueError): pass
        for child in value.values(): collect_actions(child,output)
    elif isinstance(value,list):
        for child in value: collect_actions(child,output)
