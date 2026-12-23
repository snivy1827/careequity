"""Skip only confirmed scheduled publications. Check all three public files."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from weekly import TZ, W, datetime, label, sunday

SITE = 'https://snivy1827.github.io/careequity/'
FILES = ('source.json', 'archive.json', 'index.html')


def hashes():
    return {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in FILES}


def published(expected):
    for name in FILES:
        with urlopen(SITE + name + '?check=' + str(time.time_ns()), timeout=15) as response:
            if hashlib.sha256(response.read()).hexdigest() != expected[name]:
                return False
    return True


def done(files, now):
    source = json.loads(files['source.json'])
    week = sunday(now.date())
    return (source.get('event') == 'schedule'
            and source['week'] == label(week - W)
            and sunday(datetime.fromisoformat(source['checked']).astimezone(TZ).date()) == week
            and label(week + W) in json.loads(files['archive.json'])
            and published(hashes()))


if __name__ == '__main__':
    if sys.argv[1] == 'check':
        skip = False
        if os.environ['GITHUB_EVENT_NAME'] == 'schedule':
            files = {name: Path(name).read_bytes() for name in FILES}
            try:
                skip = done(files, datetime.now(TZ))
            except (OSError, ValueError, KeyError) as exc:
                print('Could not confirm publication, retrying:', exc)
        msg = 'Already verified on Pages this week' if skip else 'Attempting download'
        print(msg)
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as out:
            print(msg, file=out)
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            print('needed=' + str(not skip).lower(), file=out)
    else:
        expected = json.loads(os.environ['EXPECTED'])
        for attempt in range(10):
            try:
                if not published(expected):
                    raise ValueError('Stale Pages files')
                print('Verified Pages', expected)
                break
            except (OSError, ValueError) as exc:
                if attempt == 9:
                    raise
                print(exc)
                time.sleep(12)
