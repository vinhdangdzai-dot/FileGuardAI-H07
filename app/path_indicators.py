"""Local indicators for audit events and alert grouping."""
import re
from urllib.parse import unquote


def safe_features(raw, decision, suspicious):
    text=raw[:4096]
    views=[text]
    for _ in range(2):views.append(unquote(views[-1],errors='replace'))
    normalized=[v.replace('\\','/') for v in views]
    return {'decision':decision if decision in {'ALLOW','BLOCK','MISS'} else 'BLOCK',
            'ml_alert':bool(suspicious),'parent_components':min(4,max(v.split('/').count('..') for v in normalized)),
            'absolute_style':any(v.startswith('/') or bool(re.match(r'^[A-Za-z]:',v)) for v in normalized),
            'backslash':any('\\' in v for v in views),
            'structural_encoding':any(bool(re.search(r'%(?:2e|2f|5c|25|00)',v,re.I)) for v in views),
            'remaining_decode_changes':min(2,sum(views[i]!=views[i+1] for i in range(2))),
            'length_bucket':'long' if len(raw)>256 else 'medium' if len(raw)>64 else 'short'}
