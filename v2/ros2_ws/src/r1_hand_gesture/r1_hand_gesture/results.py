"""JSON-compatible multi-hand output, independent of MediaPipe imports."""
import math
GESTURES={'Thumb_Up','Thumb_Down','Victory','Open_Palm','Closed_Fist','Pointing_Up','ILoveYou'}
CONNECTIONS=[(0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),
             (9,13),(13,14),(14,15),(15,16),(13,17),(17,18),(18,19),(19,20),(0,17)]


def serialize_result(result,threshold):
    hands=[]
    for i,landmarks in enumerate(result.hand_landmarks):
        categories=result.gestures[i] if i<len(result.gestures) else []
        top=max(categories,key=lambda category:category.score,default=None)
        score=float(top.score) if top is not None else 0.
        gesture=top.category_name if top is not None and math.isfinite(score) and score>=threshold and top.category_name in GESTURES else 'None'
        handedness=result.handedness[i] if i<len(result.handedness) else []
        hand=max(handedness,key=lambda category:category.score,default=None)
        points=[{'x':float(p.x),'y':float(p.y),'z':float(p.z)} for p in landmarks]
        if not all(math.isfinite(v) for point in points for v in point.values()): continue
        hands.append({'index':i,'gesture':gesture,'score':score if gesture!='None' else 0.,
                      'handedness':hand.category_name if hand else 'Unknown',
                      'landmarks':points})
    known=[hand for hand in hands if hand['gesture']!='None']
    best=max(known,key=lambda hand:hand['score'],default=None)
    return hands,(best['gesture'] if best else 'None' if hands else 'No_Hand'),(best['score'] if best else 0.)
