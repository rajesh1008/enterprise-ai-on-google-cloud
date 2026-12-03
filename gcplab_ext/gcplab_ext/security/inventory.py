"""Selected installed-package metadata inventory and narrow dated advisory matching."""
import importlib.metadata as md
from packaging.utils import canonicalize_name
from packaging.specifiers import SpecifierSet
from packaging.version import Version
from .assurance import digest
NAMES=('numpy','pandas','scipy','scikit-learn','cryptography','packaging','pip','setuptools','requests','joblib','threadpoolctl')
ADVISORIES=(dict(id='GHSA-4xh5-x5gv-qwph',name='pip',affected='<=25.2',fixed='25.3',url='https://github.com/advisories/GHSA-4xh5-x5gv-qwph',condition='fallback tar extraction on Python lacking PEP 706'),dict(id='GHSA-9wx4-h78v-vm56',name='requests',affected='<2.32.0',fixed='2.32.0',url='https://github.com/advisories/GHSA-9wx4-h78v-vm56',condition='session connection reuse following disabled TLS verification'))
def inventory():
    rows=[]
    for name in NAMES:
        d=md.distribution(name); meta=d.metadata
        record=d.read_text('RECORD'); metadata=d.read_text('METADATA')
        rows.append(dict(name=canonicalize_name(name),version=d.version,metadata_sha256=digest(metadata.encode()) if metadata else None,record_sha256=digest(record.encode()) if record else None,license_expression=meta.get('License-Expression'),license_classifiers=[c for c in meta.get_all('Classifier',[]) if c.startswith('License ::')],requires_dist=meta.get_all('Requires-Dist',[])))
    return rows

def match(rows):
    by={r['name']:r['version'] for r in rows};return [a|{'observed':by.get(a['name']),'version_match':a['name'] in by and Version(by[a['name']]) in SpecifierSet(a['affected'])} for a in ADVISORIES]
