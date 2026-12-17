"""Fit voxel decision tree on two preprocessed BraTS FLAIR scans, fixed test ID 01019."""
import json
import sys
from pathlib import Path

import nibabel as nib
import numpy as np
from sklearn.tree import DecisionTreeClassifier

root = Path(sys.argv[1])
rng = np.random.default_rng(1017)
features, labels = [], []
for case in ("01017", "01018"):
    def load(kind):
        return np.asarray(nib.load(root/f"BraTS2021_{case}_{kind}.nii.gz").dataobj)
    v = load("flair").astype(float)
    positive = v > 0
    avg, sd = v[positive].mean(), v[positive].std()
    xyz = np.array(np.unravel_index(rng.choice(np.flatnonzero(positive),100000,replace=False),v.shape))
    def sample(coords):
        return (v[tuple(np.clip(coords,0,np.array(v.shape)[:,None]-1))]-avg)/sd
    local = [sample(xyz)]
    for distance in (2,5):
        nearby = [sample(xyz+sign*distance*axis[:,None]) for axis in np.eye(3,dtype=int) for sign in (-1,1)]
        local.append(np.mean(nearby,axis=0))
    features.append(np.stack(local,axis=1))
    labels.append(load("seg")[tuple(xyz)]>0)
tree = DecisionTreeClassifier(max_depth=5,min_samples_leaf=150,random_state=1017).fit(np.vstack(features),np.concatenate(labels)).tree_
data=dict(left=tree.children_left.tolist(),right=tree.children_right.tolist(),feature=tree.feature.tolist(),
          cut=tree.threshold.tolist(),vote=tree.value[:,0,:].argmax(axis=1).tolist())
Path(__file__).with_name("flair_tree.js").write_text("const flairTree = "+json.dumps(data)+";\n")
