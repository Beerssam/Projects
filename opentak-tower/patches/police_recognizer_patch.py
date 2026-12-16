import pathlib, sys
path = pathlib.Path.home() / '.opentakserver_venv/lib/python3.13/site-packages/adsbxcot/functions.py'
block = '''# --- Sam-approved local agency aircraft recognizer (20261216) ---
# Standard blue friendly only, no custom icon. Keys are registrations
# without leading N; values are (agency, contact label).
AGENCY_AIRCRAFT = {
    # Kansas City Police Department
    "690PD": ("KCPD", "KCPD 690"),
    "691PD": ("KCPD", "KCPD 691"),
    "692PD": ("KCPD", "KCPD 692"),
    # Kansas Highway Patrol
    "650HP": ("Kansas Highway Patrol", "KHP N650HP"),
    "670HP": ("Kansas Highway Patrol", "KHP N670HP"),
    "900HP": ("Kansas Highway Patrol", "KHP N900HP"),
    "940HP": ("Kansas Highway Patrol", "KHP N940HP"),
    "950HP": ("Kansas Highway Patrol", "KHP N950HP"),
    "600HP": ("Kansas Highway Patrol", "KHP N600HP"),
    "550KS": ("Kansas Highway Patrol", "KHP N550KS"),
    # Missouri State Highway Patrol (explicit tails only, no generic MP pattern)
    "77MP": ("Missouri State Highway Patrol", "MSHP N77MP"),
    "79MP": ("Missouri State Highway Patrol", "MSHP N79MP"),
    "81MP": ("Missouri State Highway Patrol", "MSHP N81MP"),
    "83MP": ("Missouri State Highway Patrol", "MSHP N83MP"),
    "86MP": ("Missouri State Highway Patrol", "MSHP N86MP"),
    "90MP": ("Missouri State Highway Patrol", "MSHP N90MP"),
    "93MP": ("Missouri State Highway Patrol", "MSHP N93MP"),
    "94MP": ("Missouri State Highway Patrol", "MSHP N94MP"),
    "95MP": ("Missouri State Highway Patrol", "MSHP N95MP"),
    "96MP": ("Missouri State Highway Patrol", "MSHP N96MP"),
    # LifeFlight Eagle / Childrens Mercy
    "919CM": ("LifeFlight Eagle", "Childrens Mercy"),
    "933TG": ("LifeFlight Eagle", "LifeFlight N933TG"),
    "302LE": ("LifeFlight Eagle", "LifeFlight N302LE"),
    "505LE": ("LifeFlight Eagle", "LifeFlight N505LE"),
    "9441G": ("LifeFlight Eagle", "LifeFlight N9441G"),
    # Missouri Conservation
    "402MC": ("Missouri Conservation", "MO Conservation N402MC"),
    "84MC": ("Missouri Conservation", "MO Conservation N84MC"),
    # Kansas Wildlife and Parks
    "3920C": ("Kansas Wildlife and Parks", "KS Wildlife N3920C"),
}


def recognize_agency_aircraft(reg):
    if not reg:
        return None
    key = str(reg).strip().upper()
    if key.startswith("N"):
        key = key[1:]
    return AGENCY_AIRCRAFT.get(key)


'''
integration = '''    agency = recognize_agency_aircraft(reg)
    if agency:
        callsign = agency[1]
        cot_type = "a-f-A-C-H" if str(cat).strip().upper() in ("7", "A7") else "a-f-A-C-F"
        remarks_fields.insert(0, " ".join(filter(None, [agency[0], reg, craft_type])))
'''
text = path.read_text()
anchor1 = 'def adsbx_to_cot_xml(  # NOQA pylint: disable=too-many-locals,too-many-branches,too-many-statements\n'
anchor2 = '    contact = ET.Element("contact")\n'
print('anchor1_count=', text.count(anchor1), 'anchor2_count=', text.count(anchor2), 'existing=', text.count('AGENCY_AIRCRAFT'))
if text.count(anchor1) != 1 or text.count(anchor2) != 1 or 'AGENCY_AIRCRAFT' in text:
    print('ABORT unchanged: anchor mismatch')
    sys.exit(1)
text = text.replace(anchor1, block + anchor1)
text = text.replace(anchor2, integration + anchor2)
path.write_text(text)
print('WROTE', path)
