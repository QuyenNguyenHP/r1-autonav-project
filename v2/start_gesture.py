#!/usr/bin/env python3
"""Start gesture recognition and automatic gesture-triggered arm actions; camera runs separately."""
from hand_gesture import main
from runtime import cli

if __name__=='__main__': cli(lambda:main(with_actions=True))
