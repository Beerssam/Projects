import sys
from pathlib import Path
sp = next(Path.home().glob('.opentakserver_venv/lib/*/site-packages'))
SJ = sp / 'opentakserver/blueprints/scheduled_jobs.py'
EH = sp / 'opentakserver/eud_handler/EudHandler.py'

def load(p):
    raw = p.read_bytes()
    nl = '\r\n' if b'\r\n' in raw else '\n'
    return raw.decode('utf-8').replace('\r\n', '\n').split('\n'), nl

def save(p, lines, nl):
    p.write_bytes(nl.join(lines).encode('utf-8'))

def find(lines, exact):
    idx = [i for i, l in enumerate(lines) if l == exact]
    assert len(idx) == 1, 'anchor count %d for %r' % (len(idx), exact)
    return idx[0]

sj, sj_nl = load(SJ)
eh, eh_nl = load(EH)
assert '_adsb_pull_guard' not in '\n'.join(sj), 'scheduled_jobs already patched'
assert '_adsb_pull_triggered' not in '\n'.join(eh), 'EudHandler already patched'

# --- scheduled_jobs.py ---
i = find(sj, 'import datetime')
assert sj[i + 1] == 'import json', 'import anchor mismatch'
sj[i + 1:i + 1] = ['import fcntl', 'import os', 'import time']

helper = [
    '_ADSB_GUARD_PATH = os.path.expanduser("~/ots/.adsb_last_pull")',
    '',
    '',
    'def _adsb_pull_guard():',
    '    """Shared 60s debounce for scheduled and on-connect ADS-B pulls."""',
    '    try:',
    '        fd = os.open(_ADSB_GUARD_PATH, os.O_CREAT | os.O_RDWR, 0o644)',
    '        try:',
    '            fcntl.flock(fd, fcntl.LOCK_EX)',
    '            now = time.time()',
    '            st = os.fstat(fd)',
    '            last = st.st_mtime if st.st_size > 0 else 0',
    '            if now - last < 60:',
    '                logger.info("ADS-B pull skipped (debounce, %.0fs since last pull)", now - last)',
    '                return False',
    '            os.ftruncate(fd, 0)',
    '            os.lseek(fd, 0, os.SEEK_SET)',
    '            os.write(fd, str(now).encode())',
    '            os.utime(_ADSB_GUARD_PATH, (now, now))',
    '            logger.info("ADS-B pull starting")',
    '            return True',
    '        finally:',
    '            os.close(fd)',
    '    except Exception:',
    '        logger.exception("ADS-B pull guard failed; proceeding with pull")',
    '        return True',
    '',
    '',
    'def trigger_adsb_pull(app):',
    '    """On-connect ADS-B pull entry point; exception-isolated."""',
    '    try:',
    '        get_adsb_data(app)',
    '    except Exception:',
    '        logger.exception("On-connect ADS-B pull failed")',
    '',
    '',
]
i = find(sj, 'def get_adsb_data():')
assert sj[i + 1] == '    with apscheduler.app.app_context():', 'context anchor mismatch'
sj[i:i + 2] = helper + [
    'def get_adsb_data(app=None):',
    '    if not _adsb_pull_guard():',
    '        return',
    '    if app is None:',
    '        app = apscheduler.app',
    '    with app.app_context():',
]

_start = find(sj, 'def get_adsb_data(app=None):')
i = next(j for j in range(_start, len(sj)) if sj[j] == '            if r.status_code == 200:')
sj[i:i] = [
    '            if r.status_code == 429:',
    '                logger.warning("ADS-B pull rate limited (429); backing off")',
    '            elif r.status_code != 200:',
    '                logger.warning("ADS-B pull failed with status %s; backing off", r.status_code)',
]

cot = [j for j, l in enumerate(sj) if 'adsbxcot.adsbx_to_cot(craft, known_craft=None)' in l]
assert len(cot) == 1, 'adsbx_to_cot anchor count %d' % len(cot)
sj[cot[0]] = sj[cot[0]].replace(
    'adsbxcot.adsbx_to_cot(craft, known_craft=None)',
    'adsbxcot.adsbx_to_cot(craft, config={"COT_STALE": "300"}, known_craft=None)')

# --- EudHandler.py ---
block = [
    '        # Stage 1 on-connect ADS-B pull: once per connection, non-blocking.',
    '        try:',
    '            if not getattr(self, "_adsb_pull_triggered", False):',
    '                _adsb_group = self.app.config.get("OTS_ADSB_GROUP")',
    '                _bound = [q.get("routing_key") for q in getattr(self, "bound_queues", [])]',
    '                if _adsb_group and (_adsb_group + ".OUT") in _bound:',
    '                    self._adsb_pull_triggered = True',
    '                    from opentakserver.blueprints.scheduled_jobs import trigger_adsb_pull',
    '                    Thread(target=trigger_adsb_pull, args=(self.app,), daemon=True).start()',
    '        except Exception:',
    '            self.logger.exception("Failed to trigger on-connect ADS-B pull")',
    '',
]
block = [('    ' + l if l else l) for l in block]
i = find(eh, ' ' * 12 + 'if "phone" in contact.attrs and contact.attrs["phone"]:')
eh[i:i] = block

save(SJ, sj, sj_nl)
save(EH, eh, eh_nl)
print('PATCH_OK', SJ.name, EH.name)
