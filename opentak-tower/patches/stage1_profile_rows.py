import logging
logging.disable(logging.CRITICAL)
from datetime import datetime, timezone
from opentakserver.app import create_app
from opentakserver.extensions import db
from opentakserver.models.DeviceProfiles import DeviceProfiles
KEYS = [
    'atakControlOtherUserNotification',
    'alert_vibration',
    'alert_audible',
]
app = create_app(cli=True)
with app.app_context():
    prior = db.session.query(DeviceProfiles).all()
    print('PRIOR total=%d' % len(prior), flush=True)
    for r in prior:
        print('PRIOR key=%s value=%s class=%s enroll=%s conn=%s active=%s tool=%s eud_none=%s' % (
            r.preference_key, r.preference_value, r.value_class,
            r.enrollment, r.connection, r.active, r.tool, r.eud_uid is None), flush=True)
    now = datetime.now(timezone.utc)
    for key in KEYS:
        row = db.session.query(DeviceProfiles).filter(
            DeviceProfiles.preference_key == key,
            DeviceProfiles.eud_uid.is_(None)).first()
        if row is None:
            row = DeviceProfiles()
            db.session.add(row)
        row.preference_key = key
        row.preference_value = 'false'
        row.value_class = 'class java.lang.Boolean'
        row.enrollment = True
        row.connection = True
        row.active = True
        row.tool = None
        row.eud_uid = None
        row.publish_time = now
    db.session.commit()
    rows = db.session.query(DeviceProfiles).filter(
        DeviceProfiles.preference_key.in_(KEYS),
        DeviceProfiles.eud_uid.is_(None)).all()
    print('PROFILE verified=%d' % len(rows), flush=True)
    for r in sorted(rows, key=lambda x: x.preference_key):
        print('PROFILE key=%s value=%s class=%s enroll=%s conn=%s active=%s tool=%s eud_none=%s publish=%s' % (
            r.preference_key, r.preference_value, r.value_class,
            r.enrollment, r.connection, r.active, r.tool,
            r.eud_uid is None, r.publish_time), flush=True)
