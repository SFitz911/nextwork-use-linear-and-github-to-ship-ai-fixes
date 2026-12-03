"""Issue -> model-proposed fix -> tests as the gate -> branch, commit and push to a local remote -> review note and issue status.
Nothing merges automatically; a passing fix only moves the issue to 'In Review'."""
import ast, json, os, re, subprocess, sys, urllib.request, time
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11500/api/generate"); MODEL = os.environ.get("FIX_MODEL", "qwen2.5:3b")

def sh(cmd, cwd): return subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True)

def func_source(path, name):
    src = open(path).read(); node = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(src, node), src

def propose(issue, fsrc, failing, previous=None):
    retry = f"\nYour previous attempt failed:\n```python\n{previous}\n```\n" if previous else ""
    prompt = (f"Fix this Python function so the tests pass. Issue: {issue['title']}\n\n```python\n{fsrc}\n```\n\n"
              f"Failing test output:\n{failing[-1200:]}\n{retry}\nReply with only the corrected function in one ```python block. Standard library only.")
    r = json.load(urllib.request.urlopen(urllib.request.Request(OLLAMA, json.dumps({"model": MODEL, "prompt": prompt, "stream": False,
         "options": {"num_predict": 300, "temperature": 0}}).encode(), {"Content-Type": "application/json"}), timeout=600))
    m = re.search(r"```(?:python)?\n(.*?)```", r["response"], re.S)
    return (m.group(1) if m else r["response"]).strip()

def apply(src, old, new, name):
    tree = ast.parse(new)   # must parse, and must define exactly the function we asked about
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]   # other definitions are dropped, never spliced in
    if len(funcs) != 1: raise ValueError(f"patch must define {name}() exactly once")
    imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    body = src.replace(old, ast.get_source_segment(new, funcs[0]))
    lines = "".join(ast.get_source_segment(new, i) + "\n" for i in imports)
    return lines + body if lines and lines.strip() not in body else body

def ship(repo, issue, tracker):
    log = {"issue": issue["id"], "started": time.strftime("%H:%M:%S")}
    sh("git checkout -q main", repo); branch = f"fix/{issue['id'].lower()}"
    path = os.path.join(repo, issue["file"]); fsrc, src = func_source(path, issue["function"])
    before = sh(f"python -m pytest -q -p no:cacheprovider -k {issue['test']}", repo)
    if before.returncode == 0: log["result"] = "test already passes, nothing to do"; return log
    attempts, out, prev = [], before.stdout, None
    for n in range(int(os.environ.get("FIX_ATTEMPTS", 2))):   # each retry sees the failing output of the previous attempt
        try: new = propose(issue, fsrc, out, prev); patched = apply(src, fsrc, new, issue["function"])
        except Exception as e: attempts.append(f"rejected: {e}"); continue
        sh(f"git checkout -q -B {branch}", repo); open(path, "w").write(patched)
        target = sh(f"python -m pytest -q -p no:cacheprovider -k {issue['test']}", repo)
        if target.returncode == 0: attempts.append("passed"); break
        attempts.append("failed its test"); log.setdefault("failed_patches", []).append(new); out, prev = target.stdout, new; sh("git checkout -q -- . && git checkout -q main", repo)
    log["attempts"] = attempts
    if attempts[-1] != "passed":
        tracker[issue["id"]] = "Needs human"; log.update(result="no passing fix, nothing pushed"); return log
    log["tests"] = sh("python -m pytest -q -p no:cacheprovider", repo).stdout.strip().splitlines()[-1]
    sh(f"git commit -qam 'Fix {issue['id']}: {issue['title']}' && git push -q origin {branch}", repo)
    diff = sh(f"git diff main..{branch}", repo).stdout
    note = (f"# {issue['id']}: {issue['title']}\n\nBranch `{branch}` (pushed, not merged).\n\nTarget test `{issue['test']}` now passes. "
            f"Full suite: {log['tests']}.\n\nThe patch was proposed by {MODEL} and accepted only because the tests passed. A person still reviews and merges.\n\n```diff\n{diff}```\n")
    rd = os.environ.get("REVIEW_DIR", "docs"); os.makedirs(rd, exist_ok=True); open(f"{rd}/review-{issue['id']}.md", "w").write(note)
    sh("git checkout -q main", repo); tracker[issue["id"]] = "In Review"; log.update(result=f"pushed {branch}", patch=new); return log

def setup(work):
    sh(f"rm -rf {work} && mkdir -p {work}", "."); sh(f"git init -q --bare {work}/remote.git", ".")
    repo = f"{work}/app"; sh(f"cp -r sample_app {repo}", ".")
    sh("git init -q -b main && git add . && git -c user.name=me -c user.email=me@local commit -qm 'Initial app' "
       f"&& git remote add origin {os.path.abspath(work)}/remote.git && git push -q origin main", repo)
    sh("git config user.name me && git config user.email me@local", repo); return repo

if __name__ == "__main__":
    work = sys.argv[1] if len(sys.argv) > 1 else "/tmp/shipfix-work"; repo = setup(work); tracker = {}
    logs = [ship(repo, i, tracker) for i in json.load(open("issues.json"))]
    out = {"logs": logs, "tracker": tracker, "remote_branches": sh("git branch -r", repo).stdout.split(), "main_tests": sh("python -m pytest -q -p no:cacheprovider", repo).stdout.strip().splitlines()[-1]}
    json.dump(out, open("docs/run.json", "w"), indent=1); print(json.dumps(out, indent=1))
