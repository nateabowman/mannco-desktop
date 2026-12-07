"""Mann Co. application colors, merged into existing application settings."""
import configparser
import io
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def ini(text, sections):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    parser.read_string(text)
    for section, values in sections.items():
        if not parser.has_section(section):
            parser.add_section(section)
        for key, value in values.items():
            parser.set(section, key, str(value))
    stream = io.StringIO()
    parser.write(stream, space_around_delimiters=False)
    return stream.getvalue()

def changes(config, data):
    result = []
    def put(path, text):
        result.append({'path':path, 'text':text, 'role':'activation'})
    def read(path):
        return path.read_text() if path.exists() else ''
    css = (ROOT/'appearance/gtk.css').read_text()
    for version in ['3.0', '4.0']:
        folder = config/('gtk-'+version)
        put(folder/'gtk.css', css)
        put(folder/'settings.ini', ini(read(folder/'settings.ini'), {'Settings':{
            'gtk-application-prefer-dark-theme':'true',
            'gtk-font-name':'DejaVu Sans 10',
            'gtk-enable-event-sounds':'0',
            'gtk-enable-input-feedback-sounds':'0',
        }}))
    for app in ['qt6ct', 'qt5ct']:
        if app == 'qt5ct' and not (config/app).exists():
            continue
        colors = config/app/'colors/mannco.conf'
        put(colors, (ROOT/'appearance/qt.conf').read_text())
        put(config/app/(app+'.conf'), ini(read(config/app/(app+'.conf')), {
            'Appearance':{'color_scheme_path':colors, 'custom_palette':'true', 'style':'Fusion'},
        }))
    scheme = (ROOT/'appearance/MannCo.colors').read_text()
    put(data/'color-schemes/MannCo.colors', scheme)
    scheme_parser = configparser.ConfigParser(interpolation=None)
    scheme_parser.optionxform = str
    scheme_parser.read_string(scheme)
    sections = {s:dict(scheme_parser[s]) for s in scheme_parser.sections() if s.startswith('Colors:') or s == 'WM'}
    sections['General'] = {'ColorScheme':'MannCo'}
    put(config/'kdeglobals', ini(read(config/'kdeglobals'), sections))
    put(config/'mannco/kitty.conf', (ROOT/'appearance/kitty.conf').read_text())
    kitty = config/'kitty/kitty.conf'
    text = read(kitty)
    text = re.sub(r'(?m)^\s*include\s+.*(?:overwatch|wardogs|noctalia|mannco).*\n?', '', text)
    put(kitty, text.rstrip()+'\n\n# MANN CO. application colors\ninclude '+str(config/'mannco/kitty.conf')+'\n')
    return result
