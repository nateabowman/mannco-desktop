#!/usr/bin/env python3
"""Capture privately, then open the editor independently of the shell worker."""
import argparse
from datetime import datetime
import re
import shutil
import subprocess
import sys
import tempfile
import time


def capture(region=False):
    for tool in ['grim', 'swash', *(['slurp'] if region else [])]:
        if not shutil.which(tool):
            raise ValueError(tool + ' is not installed')
    arguments = ['grim']
    if region:
        # Slurp reads optional rectangle choices from non-terminal stdin. The
        # shell worker keeps its input pipe open; give Slurp EOF immediately.
        selection = subprocess.run(['slurp'], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True)
        if selection.returncode:
            if selection.returncode == 1 and not selection.stderr.strip():
                return 3
            raise ValueError(selection.stderr.strip() or 'Region selection failed')
        geometry = selection.stdout.strip()
        if not re.fullmatch(r'-?\d+,-?\d+ \d+x\d+', geometry):
            raise ValueError('Invalid screenshot region')
        arguments += ['-g', geometry]
    else:
        time.sleep(0.35)  # Let the flash finish before capturing it.
    with tempfile.TemporaryFile() as image, tempfile.TemporaryFile() as errors:
        result = subprocess.run([*arguments, '-'], stdout=image, stderr=errors, timeout=30)
        if result.returncode:
            errors.seek(0)
            raise ValueError(errors.read().decode(errors='replace').strip() or 'Screen capture failed')
        if image.tell() == 0:
            raise ValueError('Screen capture returned an empty image')
        image.seek(0)
        name = 'swash-' + datetime.now().strftime('%Y-%m-%d_%H-%M-%S') + '.png'
        # The editor may stay open for minutes. Never inherit collector pipes or
        # make it part of Operations' 15-second command deadline.
        editor = subprocess.Popen(['swash', '--stdin', '--name', name], stdin=image,
                                  stdout=subprocess.DEVNULL, stderr=errors,
                                  start_new_session=True)
        time.sleep(0.2)
        if editor.poll() not in (None, 0):
            errors.seek(0)
            raise ValueError(errors.read().decode(errors='replace').strip() or 'Screenshot editor failed to start')
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--region', action='store_true')
    args = parser.parse_args()
    try:
        return capture(args.region)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
