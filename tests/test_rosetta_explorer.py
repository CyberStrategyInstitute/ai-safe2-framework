"""Keep human mapping projections faithful to canonical records and review gaps."""
import importlib.util
import json
import re
from pathlib import Path

from safe2.framework import data

ROOT=Path(__file__).resolve().parents[1]


def load_script(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/f'{name}.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_explorer_embeds_exact_relationships_and_unreviewed_status():
    rendered=load_script('generate_rosetta_explorer').outputs()['dashboard/rosetta.html']
    payload=json.loads(re.search(r'<script id="mapping-data" type="application/json">(.*?)</script>',rendered,re.S)[1])
    assert payload['registry']==data('rosetta-v3.5.json')
    assert len(payload['controls'])==173
    contracts=(ROOT/'docs/CONTROLS-V3.5.md').read_text(encoding='utf-8')
    for cid,anchor in payload['control_anchors'].items():
        assert f'<a id="{anchor}"></a>' in contracts
        assert anchor==cid.lower().replace('.','-')
    assert payload['control_anchors']['P1.T1.2_ADV']=='p1-t1-2_adv'
    assert payload['audit']['approved_relationships']==0
    assert all(r['status']!='approved' for r in payload['registry']['relationships'])
    assert '<script' not in re.search(r'<script id="mapping-data" type="application/json">(.*?)</script>',rendered,re.S)[1]


def test_every_readme_html_and_root_path_has_a_disposition():
    review=load_script('review_repository_surfaces')
    outputs,errors=review.outputs()
    assert errors==[]
    import csv,io
    records=list(csv.DictReader(io.StringIO(outputs['docs/data/repository-surface-review-v35.csv'])))
    actual={r['path'] for r in records}
    expected={n for n in review.names() if Path(n).name.lower()=='readme.md' or n.endswith('.html') or '/' not in n}
    assert actual==expected
    assert next(r for r in records if r['path']=='examples/openclaw/gateway-release-v3.0.html')['disposition']=='historical-or-frozen'
    assert next(r for r in records if r['path']=='tests/fixtures/hostile/README.md')['disposition']=='test-fixture'


def test_explorer_uses_only_literal_element_names():
    template=(ROOT/'dashboard/rosetta-template.html').read_text(encoding='utf-8')
    assert 'document.createElement(tag)' not in template
    assert "default:throw new Error('Unsupported element')" in template
    assert 'e.textContent=text' in template
    assert "target.protocol==='https:'" in template
    assert "target.protocol==='http:'" in template
    assert "target.protocol==='file:'&&url.startsWith('../')" in template


def test_nist_profile_round_trip():
    import csv
    import io

    files = load_script("nist_profile").render()
    rows = list(csv.DictReader(io.StringIO(files["outcomes.csv"])))
    assert len({(row["edition"], row["outcome"]) for row in rows}) == 144
    cards = load_script("generate_rosetta_explorer").profile_cards()
    assert cards.count("<article>") == 72
    for row in rows:
        key = row["outcome"]
        slug = key.lower().replace(" ", "-").replace(".", "-")
        assert f'id="{slug}"' in files["forward.md"]
        assert row["source"] in files["forward.md"]
        assert row["result"] == "NOT TESTED"
        card = cards.split(f"<h3>{key}</h3>")[1].split("</article>")[0]
        for cid in row["control_candidates"].split("|"):
            parent = cid.split(".R")[0]
            reverse = files["reverse.md"].split(f"| [{parent}]")[1].splitlines()[0]
            assert f"[{key}](forward.md#{slug})" in reverse
            assert f">{cid}</a>" in card


def test_topic_labels_preserve_code_and_minor_words():
    style = load_script("document_style")
    assert style.title("## Help improve the framework") == "## Help Improve the Framework"
    assert style.title("## Use `safe2 check` with NEXUS") == "## Use `safe2 check` with NEXUS"
