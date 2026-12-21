"""Check tracked files only; never inspect private CVs, .env or SQLite contents."""
from pathlib import Path
import re
import subprocess


def main() -> int:
    paths = subprocess.check_output(["git", "ls-files"], text=True).splitlines()
    problems = []
    secret = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16}")
    for value in paths:
        path = Path(value)
        if value == ".env" or value.endswith((".db", ".sqlite", ".sqlite3")) or value.startswith("app/data/uploads/"):
            problems.append(value + ": private runtime data tracked")
        if path.is_file() and path.suffix in {".py", ".md", ".txt", ".yml", ".yaml", ".json", ".toml", ".example"}:
            if secret.search(path.read_text(encoding="utf-8")):
                problems.append(value + ": possible credential")
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print("Tracked-file safety checks passed (limited patterns; not a complete secret scan).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
