"""Use the original Git checkouts as local dependencies. Never run their login/installer entrypoints."""
import sys, os, subprocess
from pathlib import Path
ROOT=Path(os.environ.get("NANA_LEAD_DEPS") or Path.home()/".nana-lead-deps").expanduser().resolve()
PINS={
 "src0":("chanjing-ai/chan-skills","cf3714fde137ca5cadd191dd2db1a4a8be601c85","skills/chanjing-video-compose/scripts"),
 "src1":("chanjing-ai/chanjing-sdk","492e1b805e55d82b6a678abe0103c8dccd41f6af","src"),
 "src3":("maxazure/video-editing-skill","2a5fc0a7036088b1d40b47e19f70de9ff8804dd5","scripts"),
}
def use(*names):
    for key in names:
        repo,pin,folder=PINS[key]; base=ROOT/key
        def git(*args):
            return subprocess.check_output(["git","-C",str(base),*args],text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).strip()
        if not base.is_dir() or git("rev-parse","HEAD")!=pin or git("status","--porcelain","--",folder):
            raise RuntimeError(f"请核对本地依赖 {base}: {repo}@{pin}，不得自动替换版本")
        sys.path.insert(0,str(base/folder))
