import csv
import math
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from statistics import mean
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent


def load(relative):
    with (ROOT / relative).open(newline='') as file:
        return list(csv.DictReader(file))


class ScreenAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.references = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "id" in attributes:
            assert attributes["id"] not in self.ids, attributes["id"]
            self.ids.add(attributes["id"])
        for key in ("src", "href"):
            if attributes.get(key):
                self.references.append(urlsplit(attributes[key]))

    def verify(self):
        # These fragment links select application views in showReaderPage().
        view_routes = {"home", "tools", "brain", "example", "myfiles", "findings"}
        router = (ROOT / "research_ui.js").read_text()
        for route in view_routes:
            assert re.search(rf"""["']{re.escape(route)}["']|\b{re.escape(route)}:""", router), route
        for reference in self.references:
            if reference.scheme or reference.netloc:
                continue
            if reference.path:
                assert (ROOT / unquote(reference.path)).is_file(), reference.path
            elif reference.fragment:
                assert unquote(reference.fragment) in self.ids | view_routes, reference.fragment



def main():
    internal = load('validation/predictions.csv')
    assert len(internal) == 1416
    assert set(Counter((r['repeat_id'], r['model_id']) for r in internal).values()) == {1}
    folds = {}
    for row in internal:
        key = row['repeat_id'], row['group_id']
        assert folds.setdefault(key, row['fold']) == row['fold']

    ctrp = load('external_test/ctrp_predictions.csv')
    external_ids = [r for r in ctrp if r['test_scope'] == 'new_donor_and_line'
                    and r['expression_ok'] == 'TRUE']
    assert len(external_ids) == 398
    metadata = {row['ModelID']: row for row in ctrp}
    predictions = load('calibration/results/predictions.csv')
    bridge = load('calibration/results/bridge_predictions.csv')
    assert len(predictions) == 391 and len(bridge) == 354
    assert not ({metadata[r['ModelID']]['PatientID'] for r in predictions} &
                {metadata[r['ModelID']]['PatientID'] for r in bridge})
    for row in load('calibration/results/metrics.csv'):
        errors = [float(r[row['model']]) - float(r['observed']) for r in predictions]
        assert math.isclose(mean(map(abs, errors)), float(row['mae']), abs_tol=1e-12)
        assert math.isclose(mean(errors), float(row['bias']), abs_tol=1e-12)

    audit = load('third_screen/audit.csv')
    assert len(audit) == 503 and sum(int(r['eligible']) for r in audit) == 0
    gcsi = load('gcsi/audit.csv')
    assert len(gcsi) == 550 and all(int(r['in_window']) == 1 for r in gcsi)
    assert not load('gcsi/eligible_labels.csv')
    screen = (ROOT / 'Onco_Research_Pilot.html').read_text()
    for section in ('validation', 'external', 'common-auc', 'auc-calibration', 'third-screen', 'gcsi'):
        assert screen.count(f'id="{section}"') == 1
    assets = ScreenAssets()
    assets.feed(screen)
    assets.verify()

    training = {r['donor_id'] for r in load('azd7762_tanespimycin/training.csv')}
    bridge = {r['donor_id'] for r in load('azd7762_calibration/bridge.csv')}
    test = {r['donor_id'] for r in load('azd7762_tanespimycin/cohort.csv')}
    assert (len(training), len(bridge), len(test)) == (232, 169, 573)
    assert bridge <= training and not training & test

    print('Verified: grouped splits, external cohort, calibration isolation and metrics, CCLE audit, both donor-isolation checks, HTML sections and local assets.')


if __name__ == '__main__':
    main()
