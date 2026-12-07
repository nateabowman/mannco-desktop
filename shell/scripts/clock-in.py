#!/usr/bin/env python3
import os
from pathlib import Path
# Runtime directory is session-specific, and the marker does not contain secrets.
path=Path(os.environ['XDG_RUNTIME_DIR'])/'mannco-clocked-in'
try:
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd);print('new')
except FileExistsError:print('already')
