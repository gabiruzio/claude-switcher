"""Empacota dist/ num zip pronto para instalar: make_release.py 1.0.0. Rode build.bat antes."""
import hashlib
import sys
import zipfile
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "Claude Switcher"


def notices():
    """Licenças do que vai dentro do pacote; elas pedem para acompanhar a cópia."""
    yield "Python", (Path(sys.base_prefix) / "LICENSE.txt").read_text("utf-8")
    for package in ("imgui-bundle", "psutil", "pyinstaller"):
        texts = [f.read_text("utf-8") for f in metadata.files(package) or []
                 if ".dist-info" in str(f) and f.name.upper().startswith(("LICENSE", "COPYING"))]
        if not texts:
            raise SystemExit(f"No license file found for {package}")
        yield package, "\n\n".join(texts)


def main(version):
    app = ROOT / "dist" / NAME
    if not (app / f"{NAME}.exe").exists():
        raise SystemExit("Run build.bat first.")
    out = ROOT / "dist" / f"claude-switcher-{version}-windows-x64.zip"
    top = f"claude-switcher-{version}"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(app.rglob("*")):
            if path.is_file():
                z.write(path, f"{top}/{NAME}/{path.relative_to(app).as_posix()}")
        for name in ("install.bat", "install.ps1", "README.md"):
            z.write(ROOT / name, f"{top}/{name}")
        z.writestr(f"{top}/THIRD-PARTY-LICENSES.txt",
                   "\n\n".join(f"{'=' * 20} {name} {'=' * 20}\n\n{text}" for name, text in notices()))
    print(out)
    print(f"{out.stat().st_size / 1e6:.1f} MB  sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main(sys.argv[1])
