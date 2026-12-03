import os, sys, pytest, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import shipfix as sf
GOOD = {"slugify": "import re\ndef slugify(title):\n    return '-'.join(re.findall(r'[a-z0-9]+', title.lower()))",
        "word_count": "def word_count(text):\n    return len(text.split())"}

def test_apply_rejects_extra_or_wrong_functions():
    src = open("sample_app/textutil.py").read(); old, _ = sf.func_source("sample_app/textutil.py", "slugify")
    with pytest.raises(ValueError): sf.apply(src, old, "def other():\n    pass", "slugify")
    assert "evil" not in sf.apply(src, old, GOOD["slugify"] + "\ndef evil():\n    pass", "slugify")
    with pytest.raises(SyntaxError): sf.apply(src, old, "def slugify(:", "slugify")
    assert sf.apply(src, old, GOOD["slugify"], "slugify").startswith("import re\n")

def test_pipeline_with_stub_model(tmp_path, monkeypatch):
    os.chdir(os.path.dirname(os.path.dirname(__file__))); monkeypatch.setenv("REVIEW_DIR", str(tmp_path / "reviews"))
    monkeypatch.setattr(sf, "propose", lambda issue, f, out, prev=None: GOOD[issue["function"]] if issue["id"] == "APP-1" else "def word_count(text):\n    return 3")
    repo = sf.setup(str(tmp_path / "w")); tr = {}
    a = sf.ship(repo, {"id": "APP-1", "title": "t", "function": "slugify", "file": "textutil.py", "test": "test_slugify"}, tr)
    b = sf.ship(repo, {"id": "APP-2", "title": "t", "function": "word_count", "file": "textutil.py", "test": "test_word_count"}, tr)
    assert a["result"] == "pushed fix/app-1" and b["result"] == "no passing fix, nothing pushed" and b["attempts"] == ["failed its test"] * 2
    assert tr == {"APP-1": "In Review", "APP-2": "Needs human"}
    assert "origin/fix/app-1" in sf.sh("git branch -r", repo).stdout and "app-2" not in sf.sh("git branch -r", repo).stdout
    assert os.path.exists(tmp_path / "reviews" / "review-APP-1.md")
    assert "replace" in open(f"{repo}/textutil.py").read()   # main is untouched: nothing merges automatically
