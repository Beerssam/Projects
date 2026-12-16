import datetime, sys
from opentakserver.app import create_app, db
from opentakserver.models.DeviceProfiles import DeviceProfiles
desired = {
    'atakControlOtherUserNotification': 'false',
    'alert_vibration': 'true',
    'alert_audible': 'false',
}
def show(tag, rows):
    for r in sorted(rows, key=lambda x: x.preference_key):
        print(tag, r.preference_key, r.preference_value, 'active=', r.active, 'enroll=', r.enrollment, 'conn=', r.connection, 'publish=', r.publish_time)
app = create_app()
with app.app_context():
    rows = DeviceProfiles.query.all()
    show('BEFORE', rows)
    if {r.preference_key for r in rows} != set(desired):
        print('ABORT unchanged: unexpected profile keys')
        sys.exit(1)
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    for r in rows:
        r.preference_value = desired[r.preference_key]
        r.active = True
        r.enrollment = True
        r.connection = True
        r.publish_time = now
    db.session.commit()
    show('AFTER', DeviceProfiles.query.all())
