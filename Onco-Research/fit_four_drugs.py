"""Reproduce the first published donor fold; export portable ridge coefficients."""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from benchmark_trees import load_expression, read_rows

root = Path(__file__).resolve().parent
path = Path(sys.argv[1])
rows = [r for r in read_rows(root/'multidrug_benchmark/predictions.csv') if r['repeat']=='1']
labels = read_rows(root/'multidrug_audit/matching_labels.csv')
drugs = sorted({r['drug_id'] for r in labels})
names = {r['drug_id']:r['drug_name'] for r in labels}
ids = sorted({r['model_id'] for r in rows})
by_key = {(r['model_id'],r['drug_id']):r for r in rows}
group = {r['model_id']:r['group_id'] for r in read_rows(root/'validation/predictions.csv')}
train = [i for i in ids if by_key[i,drugs[0]]['fold']!='1']
test = sorted(set(ids)-set(train))
assert not {group[i] for i in train} & {group[i] for i in test}
values = load_expression(path,set(ids))
x = np.stack([values[i] for i in train])
genes = np.argsort(-x.var(axis=0),kind='stable')[:256]
with path.open() as source:
    header = next(csv.reader(source))[1:]
scaler = StandardScaler().fit(x[:,genes])
y = np.array([[float(by_key[i,d]['observed_auc']) for d in drugs] for i in train])
model = Ridge(alpha=len(train)).fit(scaler.transform(x[:,genes]),y)
xtest = np.stack([values[i][genes] for i in test])
pred = model.predict(scaler.transform(xtest))
archived = np.array([[float(by_key[i,d]['ridge']) for d in drugs] for i in test])
np.testing.assert_allclose(pred,archived,atol=1e-7,rtol=0)
data = dict(genes=[header[i].rsplit(' (',1)[0] for i in genes],mean=scaler.mean_.tolist(),
            scale=scaler.scale_.tolist(),coef=model.coef_.tolist(),intercept=model.intercept_.tolist(),
            drugs=[names[d] for d in drugs],train=len(train),test=len(test),
            demo_id=test[0],demo=xtest[0].tolist(),expected=pred[0].tolist())
assert len(set(data['genes']))==len(genes)
(root/'four_drugs_model.js').write_text('const fourDrugModel = '+json.dumps(data)+';\n')
print(len(train),len(test),test[0],np.abs(pred-archived).max())
