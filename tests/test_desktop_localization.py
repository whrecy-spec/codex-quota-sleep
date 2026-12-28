"""Desktop i18n contract tests; no account, actual hooks or Windows desktop needed."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from quotasleep.desktop import ERROR_TEXT

ROOT=Path(__file__).resolve().parents[1]
GUI=ROOT/'desktop'
CAT=json.loads((GUI/'strings.json').read_text(encoding='utf-8'))
XAML=(GUI/'Dashboard.xaml').read_text(encoding='utf-8')
CS=(GUI/'Program.cs').read_text(encoding='utf-8')
HAN=re.compile(r'[\u3400-\u9fff]')

class DesktopLocale(unittest.TestCase):
    def test_catalog_complete(self):
        self.assertGreater(len(CAT),100)
        for key,translations in CAT.items():
            self.assertEqual({'en','zh'},set(translations),key)
            self.assertTrue(all(v.strip() for v in translations.values()),key)
            if key not in {'language.label','language.auto'}:
                self.assertFalse(HAN.search(translations['en']),key)

    def test_view_resources_resolve(self):
        xml=ET.fromstring(XAML)
        for el in xml.iter():
            for attr,txt in el.attrib.items():
                if attr not in {'Text','Header','Title','Content','AutomationProperties.Name'}: continue
                if txt.startswith('{DynamicResource '):self.assertIn(txt[len('{DynamicResource '):-1],CAT)
                else:self.assertTrue(not HAN.search(txt) or txt=='简体中文',txt)

    def test_dynamic_and_error_keys_resolve(self):
        for key in re.findall(r'(?:L.T|new UiException)\("([^"]+)"\)',CS):self.assertIn(key,CAT)
        for event in re.findall(r'"(event\.[a-z]+)"',CS):self.assertIn(event,CAT)
        for key,legacy in ERROR_TEXT.items():self.assertEqual(legacy,CAT[key]['zh'])

    def test_bridge_preserves_error_and_adds_code(self):
        with tempfile.TemporaryDirectory() as f:
            app=Path(f)/'app';app.mkdir();shutil.copy2(GUI/'bridge.py',app);shutil.copytree(ROOT/'quotasleep',app/'quotasleep',ignore=shutil.ignore_patterns('__pycache__'))
            req={'action':'no-such-action','root':str(Path(f).resolve())}
            proc=subprocess.run([sys.executable,'-I','-B',str(app/'bridge.py')],input=json.dumps(req),text=True,capture_output=True,check=True)
            result=json.loads(proc.stdout)
            self.assertEqual(result,{'ok':False,'errorCode':'bridge.action','error':CAT['bridge.action']['zh']})

    def test_packager_includes_languages(self):
        build=(ROOT/'tools/build_desktop.py').read_text(encoding='utf-8')
        for asset in ('LanguagePreference.cs','Localization.cs','strings.json','QUICKSTART.en.txt'):
            self.assertIn(asset,build);self.assertTrue((GUI/asset).is_file())
        self.assertIn('简体中文',XAML);self.assertIn('English',XAML)
