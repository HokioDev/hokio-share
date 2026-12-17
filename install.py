"""Install this local checkout into the current user's selected skill directories."""
import argparse
from pathlib import Path
import shutil

SKILL = "hokio-share"
SOURCE = Path(__file__).resolve().parent / "plugins" / "hokio" / "skills" / SKILL
FILES = ("SKILL.md", "agents/openai.yaml", "scripts/share.py")


def install(home, target):
    roots = {"codex": home / ".agents", "claude": home / ".claude"}
    paths = [root / "skills" / SKILL for name, root in roots.items() if target in ("both", name)]
    for dest in paths:
        if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
            raise SystemExit(f"Unexpected destination: {dest}")
        if dest.exists() and any(not (dest / f).is_file() or
                                 (dest / f).read_bytes() != (SOURCE / f).read_bytes() for f in FILES):
            raise SystemExit(f"Existing skill differs. Review it before updating: {dest}")
    for dest in paths:
        if not dest.exists():
            dest.mkdir(parents=True)
            for f in FILES:
                (dest / f).parent.mkdir(exist_ok=True)
                shutil.copyfile(SOURCE / f, dest / f)
        print(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("codex", "claude", "both"), nargs="?", default="both")
    install(Path.home(), parser.parse_args().target)
