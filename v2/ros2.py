#!/usr/bin/env python3
import sys
from runtime import cli,execute

if __name__=='__main__':
    cli(lambda:execute(['-c','from ros2cli.cli import main; raise SystemExit(main())',*sys.argv[1:]]))
