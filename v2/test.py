#!/usr/bin/env python3
import os
import secrets
from runtime import cli,execute

if __name__=='__main__':
    os.environ['ROS_DOMAIN_ID']=os.environ.get('R1_TEST_DOMAIN',str(100+secrets.randbelow(100)))
    cli(lambda:execute(['-m','unittest','discover','-s','tests','-v']))
