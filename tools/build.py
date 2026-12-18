# -*- coding: utf-8 -*-
"""Builds the add-in from the readable sources.

    python tools/build.py            # same add-in ID as before (default)
    python tools/build.py --new-id   # fresh add-in ID (ArcMap then treats it as a separate add-in)

Steps: src/straightcorner_addin.py -> Install/ (ASCII only, Greek as \\u escapes, which is what ArcMap
10.1's Python 2.7 needs), config.xml, and dist/straightcorner_vX.Y.esriaddin.
The version comes from VERSION in the source file.
"""
import io
import os
import re
import sys
import uuid
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from config_items import ITEMS          # noqa: E402

P = 'apoplous_straightcorner_addin'


def esc_xml(s):
    return ''.join(ch if ord(ch) < 128 else '&#x%X;' % ord(ch) for ch in s)


def esc_py(s):
    return ''.join(ch if ord(ch) < 128 else '\\u%04x' % ord(ch) for ch in s)


def main():
    src = io.open(os.path.join(ROOT, 'src', 'straightcorner_addin.py'), encoding='utf-8').read()
    version = re.search(r'^VERSION = "([^"]+)"', src, re.M).group(1)

    id_file = os.path.join(ROOT, 'tools', 'addin_id.txt')
    if '--new-id' in sys.argv or not os.path.exists(id_file):
        io.open(id_file, 'w').write(str(uuid.uuid4()).upper() + '\n')
    guid = io.open(id_file).read().strip()

    io.open(os.path.join(ROOT, 'Install', 'straightcorner_addin.py'), 'w', encoding='ascii').write(esc_py(src))

    cmds, refs = '', ''
    for kind, i, cls, cap, img, tip, msg, hlp in ITEMS:
        ident = '%s.%s' % (P, i)
        if kind == 'ComboBox':
            cmds += ('        <ComboBox caption="%s" category="Straight Corner" class="%s" id="%s" '
                     'itemSizeString="WWWWWWWWWW" message="%s" rows="6" sizeString="WWWWWWWWWW" tip="%s" />\n'
                     % (cap, cls, ident, esc_xml(msg), esc_xml(tip)))
        else:
            cmds += ('        <%s caption="%s" category="Straight Corner" class="%s" id="%s" image="Images/%s.png" '
                     'message="%s" tip="%s">\n          <Help heading="Straight Corner">%s</Help>\n        </%s>\n'
                     % (kind, cap, cls, ident, img, esc_xml(msg), esc_xml(tip), esc_xml(hlp), kind))
        refs += '            <%s refID="%s" />\n' % (kind, ident)
    xml = u'''<?xml version="1.0" encoding="utf-8"?>
<ESRI.Configuration xmlns="http://schemas.esri.com/Desktop/AddIns" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <Name>Straight Corner</Name>
  <AddInID>{%s}</AddInID>
  <Description>Moves a polygon corner vertex so the side continues straight through the inner vertex. Guide line, slide and exact-area tools.</Description>
  <Version>%s</Version>
  <Image>Images/icon.png</Image>
  <Author>apoplous</Author>
  <Company>apoplous</Company>
  <Date>12/16/2026</Date>
  <Targets>
    <Target name="Desktop" version="10.1" />
  </Targets>
  <AddIn language="PYTHON" library="straightcorner_addin.py" namespace="straightcorner_addin">
    <ArcMap>
      <Commands>
%s      </Commands>
      <Toolbars>
        <Toolbar id="%s.toolbar" caption="Straight Corner" showInitially="true">
          <Items>
%s          </Items>
        </Toolbar>
      </Toolbars>
    </ArcMap>
  </AddIn>
</ESRI.Configuration>
''' % (guid, version, cmds, P, refs)
    io.open(os.path.join(ROOT, 'config.xml'), 'w', encoding='ascii').write(xml)

    out = os.path.join(ROOT, 'dist', 'straightcorner_v%s.esriaddin' % version)
    if not os.path.isdir(os.path.dirname(out)):
        os.makedirs(os.path.dirname(out))
    z = zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED)
    z.write(os.path.join(ROOT, 'config.xml'), 'config.xml')
    for folder in ('Images', 'Install'):
        for name in sorted(os.listdir(os.path.join(ROOT, folder))):
            if name.endswith('.png') or name == 'straightcorner_addin.py':
                z.write(os.path.join(ROOT, folder, name), folder + '/' + name)
    z.close()
    print('built ' + out)


if __name__ == '__main__':
    main()
