"""One automatic request per gesture episode, with explicit no-hand rearm."""
class AutoGestureGate:
    def __init__(self,stable_time=.7,release_time=.7):
        self.stable_time=stable_time;self.release_time=release_time
        self.latched=None;self.candidate=None;self.since=None;self.absent_since=None
    def reset_candidate(self):
        self.candidate=None;self.since=None;self.absent_since=None
    def update(self,now,gesture,ready,clear=False):
        if clear:
            self.candidate=None;self.since=None
            if self.absent_since is None: self.absent_since=now
            if now-self.absent_since>=self.release_time: self.latched=None
            return False
        self.absent_since=None
        if gesture is None or not ready or gesture==self.latched:
            self.candidate=None;self.since=None
            return False
        if gesture!=self.candidate:
            self.candidate=gesture;self.since=now
            return False
        if now-self.since<self.stable_time: return False
        self.latched=gesture;self.candidate=None;self.since=None
        return True
