from pathlib import Path
import subprocess
import sys
import tempfile
from behave import given,when,then
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"watch"))
from beta_source import resolve

@given('an unmerged commit tagged "{tag}"')
def branch(c,tag):
    temp=tempfile.TemporaryDirectory()
    c.add_cleanup(temp.cleanup)
    c.repo=temp.name
    def git(*cmd):
        return subprocess.check_output(["git","-C",c.repo,*cmd],text=True).strip()
    c.git=git
    git("init","-q","-b","main")
    git("config","user.email","qa@example.invalid")
    git("config","user.name","QA")
    git("commit","--allow-empty","-qm","Stable")
    c.main=git("rev-parse","HEAD")
    git("switch","-qc","beta/voice")
    git("commit","--allow-empty","-qm","Still in beta")
    git("tag",tag)
    c.sha=git("rev-parse","HEAD")
    c.tag=tag

@when('I resolve it for "{product}" with {selection}')
def select(c,product,selection):
    assert selection in ("the pinned commit","another commit")
    try:
        c.selected=resolve(c.repo,c.tag,product,c.sha if selection=="the pinned commit" else c.main)
    except ValueError:
        c.selected=None

@then('the selected Apple version is "{version}"')
def version(c,version):
    assert c.selected[0]==c.sha and c.selected[1].removeprefix("v")==version

@then("main is still at its original commit")
def unchanged(c):
    assert c.git("rev-parse","main")==c.main!=c.sha

@then("beta selection is denied")
def denied(c):
    assert c.selected is None
