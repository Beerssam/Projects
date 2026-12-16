import pathlib, sys
V = pathlib.Path.home() / '.opentakserver_venv/lib/python3.13/site-packages'
jobs = [
    (V / 'ots_aisstream_plugin/WebsocketWrapper.py', [
        ('        # contact removed 20261216; ship name remains in remarks\n',
         '        event = add_detail(event, "contact", {"callsign": ship_name})\n'),
    ]),
    (V / 'adsbxcot/functions.py', [
        ('    # contact removed 20261216 ATAK flood fix; flight/hex remain in remarks\n',
         '    contact = ET.Element("contact")\n    contact.set("callsign", str(callsign))\n'),
        ('    detail.append(track)\n',
         '    detail.append(contact)\n    detail.append(track)\n'),
    ]),
]
planned = []
for path, reps in jobs:
    text = path.read_text()
    for old, new in reps:
        n = text.count(old)
        print(path.name, 'anchor_count=', n, repr(old[:60]))
        if n != 1:
            print('ABORT unchanged: anchor mismatch')
            sys.exit(1)
        text = text.replace(old, new)
    planned.append((path, text))
for path, text in planned:
    path.write_text(text)
    print('WROTE', path)
