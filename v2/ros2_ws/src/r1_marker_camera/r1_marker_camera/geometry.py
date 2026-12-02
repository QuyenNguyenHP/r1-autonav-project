"""Marker pose helpers. All coordinates remain in the colour optical frame."""
import math
import cv2
import numpy as np


def rotation_quaternion(rotation):
    # Unit quaternion xyzw; robust for the near-180deg rotation of a front marker.
    r=np.asarray(rotation,dtype=float)
    trace=np.trace(r)
    if trace>0:
        s=math.sqrt(trace+1.)*2
        q=[(r[2,1]-r[1,2])/s,(r[0,2]-r[2,0])/s,(r[1,0]-r[0,1])/s,s/4]
    else:
        i=int(np.argmax(np.diag(r)));j=(i+1)%3;k=(i+2)%3
        s=math.sqrt(max(0.,1.+r[i,i]-r[j,j]-r[k,k]))*2
        q=[0.,0.,0.,0.];q[i]=s/4
        q[j]=(r[j,i]+r[i,j])/s;q[k]=(r[k,i]+r[i,k])/s
        q[3]=(r[k,j]-r[j,k])/s
    q=np.array(q);return q/np.linalg.norm(q)


def estimate_pose(corners, size, matrix, distortion, max_error=3.):
    s=size/2
    points=np.array([[-s,s,0],[s,s,0],[s,-s,0],[-s,-s,0]],np.float32)
    ok,rvec,tvec=cv2.solvePnP(points,np.asarray(corners,np.float32).reshape(4,2),
        matrix,distortion,flags=cv2.SOLVEPNP_IPPE_SQUARE)
    if not ok or not np.isfinite(tvec).all() or not np.isfinite(rvec).all() or tvec[2,0]<=0:
        raise ValueError('invalid PnP pose')
    projected,_=cv2.projectPoints(points,rvec,tvec,matrix,distortion)
    error=float(np.sqrt(np.mean(np.sum((projected.reshape(4,2)-np.asarray(corners).reshape(4,2))**2,axis=1))))
    if not math.isfinite(error) or error>max_error:
        raise ValueError(f'reprojection error {error:.1f}px')
    rotation,_=cv2.Rodrigues(rvec)
    return tvec.reshape(3),rotation_quaternion(rotation),rvec,tvec
