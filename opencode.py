"""Enable Hokio in an OpenCode project without replacing existing config."""
import argparse
import json
import sys
from pathlib import Path


def configure(project, plugin):
    project = project.resolve()
    target = project / "opencode.json"
    if not project.is_dir() or target.is_symlink() or (project / "opencode.jsonc").exists():
        raise SystemExit("Use a project directory with no opencode.jsonc or config symlinks.")
    config = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    config.setdefault("$schema", "https://opencode.ai/config.json")
    skill_path = (plugin / "skills").as_posix()
    paths = config.setdefault("skills", {}).setdefault("paths", [])
    servers = config.setdefault("mcp", {})
    server = {"type": "local", "command": [sys.executable, "-I", (plugin / "server.py").as_posix()]}
    commands = config.setdefault("command", {})
    command = {"description": "Verify a Hokio HTTPS preview on a specified port",
               "template": "Use the hokio-share skill to share my local preview on port $1 and verify the link."}
    if servers.get("hokio", server) != server or commands.get("hokio-share", command) != command:
        raise SystemExit("Hokio settings already exist and differ. Review opencode.json first.")
    if skill_path in paths and "hokio" in servers and "hokio-share" in commands:
        return target
    if skill_path not in paths:
        paths.append(skill_path)
    servers["hokio"] = server
    commands["hokio-share"] = command
    tmp = project / ".hokio-opencode.tmp"
    with tmp.open("x", encoding="utf-8") as stream:
        json.dump(config, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    tmp.replace(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    print(configure(parser.parse_args().project, Path(__file__).resolve().parent / "plugins" / "hokio"))
