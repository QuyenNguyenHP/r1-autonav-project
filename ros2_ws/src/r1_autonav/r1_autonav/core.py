import math

def velocity(x, y, target=1.5):
    if not all(map(math.isfinite, (x, y))) or x <= 0:
        return 0., 0.
    theta = math.atan2(y, x)
    error = math.hypot(x, y) - target
    vx = min(.15, .4 * error) if error > .05 and abs(theta) < math.pi/6 else 0.
    wz = max(-.25, min(.25, .8 * theta)) if abs(theta) > math.radians(5) else 0.
    return vx, wz

def fresh(now, stamp, timeout):
    return math.isfinite(stamp) and 0 <= now - stamp <= timeout

def ramp(current, desired, rate, dt):
    return current + max(-rate*dt, min(rate*dt, desired-current))
