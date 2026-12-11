"""Local Inline XBRL export, issued only after EFRAG/Arelle validation."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


class EfragUnavailable(RuntimeError):
    pass


class EfragValidationError(ValueError):
    pass


def export_validated(workbook: bytes) -> bytes:
    script = Path(os.environ.get("EFRAG_CONVERTER", ""))
    taxonomy = Path(os.environ.get("EFRAG_TAXONOMY", ""))
    if not script.is_file() or not os.environ.get("EFRAG_TAXONOMY") or not taxonomy.exists():
        raise EfragUnavailable("A helyi EFRAG-konverter és taxonómiacsomag még nincs beállítva.")

    with TemporaryDirectory(prefix="efrag-xbrl-") as directory:
        work = Path(directory)
        source, output = work / "report.xlsx", work / "report.html"
        source.write_bytes(workbook)
        command = [
            os.environ.get("EFRAG_PYTHON") or sys.executable,
            str(Path(__file__).with_name("efrag_cli.py")), str(script.resolve()),
            str(source), str(output), str(taxonomy.resolve()),
        ]
        try:
            result = subprocess.run(command, cwd=work, capture_output=True, timeout=60, check=False,
                                    encoding="utf-8", errors="replace",
                                    env={**os.environ, "PYTHONUTF8": "1"})
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise EfragUnavailable("A helyi EFRAG-konverter futtatása nem sikerült.") from exc

        marker = "EFRAG_RESULT="
        verdict_line = next((line[len(marker):] for line in reversed(result.stdout.splitlines())
                             if line.startswith(marker)), None)
        if result.returncode or verdict_line is None:
            raise EfragUnavailable("A helyi EFRAG-konverter nem adott használható validálási eredményt.")
        verdict = json.loads(verdict_line)
        if verdict.get("valid") is not True:
            detail = " ".join(str(item) for item in verdict.get("errors", [])[:3])[:1000]
            raise EfragValidationError(detail or "A jelentés nem ment át az EFRAG-validáláson.")
        if not output.is_file():
            raise EfragUnavailable("A konverter nem adott ki Inline XBRL-fájlt.")
        return output.read_bytes()
