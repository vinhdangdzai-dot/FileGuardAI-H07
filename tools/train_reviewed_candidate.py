"""Train an isolated LR candidate from human-reviewed labels; never deploy it."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.ml_features import FEATURE_NAMES,extract_features
from ml.external_corpus import canonical_key
from ml.strict_groups import strict_split


def metrics(truth,prediction):
    return {'accuracy':float(accuracy_score(truth,prediction)),
            'precision':float(precision_score(truth,prediction,zero_division=0)),
            'recall':float(recall_score(truth,prediction,zero_division=0)),
            'f1':float(f1_score(truth,prediction,zero_division=0)),
            'confusion_matrix':confusion_matrix(truth,prediction,labels=[0,1]).tolist()}


def model(c,seed=2026):
    return Pipeline([('scale',StandardScaler()),('model',LogisticRegression(
        C=c,max_iter=1000,class_weight='balanced',random_state=seed))])


def read_reviewed(path):
    path=Path(path)
    if path.stat().st_size>32*1024*1024:raise ValueError('Reviewed dataset is too large')
    with path.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream);required={'path','label','family','reviewed_by','reviewed_at'}
        if not required<=set(reader.fieldnames or []):raise ValueError('Missing review provenance columns')
        rows=list(reader)
    if len(rows)<60 or len({r['path'] for r in rows})!=len(rows):raise ValueError('Need at least 60 unique paths')
    if any(r['label'] not in {'0','1'} or not r['family'].strip() or not r['reviewed_by'].strip()
           or not r['reviewed_at'].strip() for r in rows):raise ValueError('Every row requires a reviewed binary label and provenance')
    return rows


def train_candidate(source,output,seed=2026):
    source=Path(source).resolve();output=Path(output).resolve()
    production=(ROOT/'artifacts/model.joblib').resolve()
    if output==production or output.is_relative_to(production.parent):
        raise ValueError('Candidate output must stay outside the production artifacts directory')
    output.mkdir(parents=True,exist_ok=False)
    rows=read_reviewed(source)
    split,audit=strict_split(rows,seed)
    x={name:np.asarray([extract_features(r['path']) for r in part]) for name,part in split.items()}
    y={name:np.asarray([int(r['label']) for r in part]) for name,part in split.items()}
    candidates=[]
    for c in (0.1,1.0,10.0):
        candidate=model(c,seed);candidate.fit(x['train'],y['train'])
        result=metrics(y['validation'],candidate.predict(x['validation']))
        candidates.append({'C':c,**result})
    selected=max(candidates,key=lambda item:(item['f1'],item['recall'],-item['C']))['C']
    fit_rows=split['train']+split['validation']
    final=model(selected,seed);final.fit(np.asarray([extract_features(r['path']) for r in fit_rows]),
                                        np.asarray([int(r['label']) for r in fit_rows]))
    test_result=metrics(y['test'],final.predict(x['test']))
    artifact=output/'candidate_model.joblib';joblib.dump(final,artifact)
    with (output/'split.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['path','label','family','reviewed_by','reviewed_at','partition'])
        writer.writeheader()
        for partition,part in split.items():
            for row in part:writer.writerow({k:row[k] for k in writer.fieldnames if k!='partition'}|{'partition':partition})
    result={'created_at_utc':datetime.now(timezone.utc).isoformat(),'candidate_only':True,
            'production_model_unchanged':True,'seed':seed,'selected_C':selected,
            'selection_on_validation':candidates,'independent_test':test_result,'split':audit,
            'dataset':{'sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'rows':len(rows),
                       'labels':dict(Counter(r['label'] for r in rows)),
                       'exact_duplicate_excess':len(rows)-len({r['path'] for r in rows}),
                       'canonical_duplicate_excess':len(rows)-len({canonical_key(r['path']) for r in rows})},
            'runtime':{'python':platform.python_version(),'sklearn':sklearn.__version__},
            'feature_names':FEATURE_NAMES,'candidate_sha256':hashlib.sha256(artifact.read_bytes()).hexdigest()}
    (output/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviewed_csv',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,default=2026)
    args=parser.parse_args()
    result=train_candidate(args.reviewed_csv,args.output,args.seed)
    print(json.dumps({'candidate_only':True,'output':str(args.output),'independent_test':result['independent_test']},ensure_ascii=False))


if __name__=='__main__':main()
