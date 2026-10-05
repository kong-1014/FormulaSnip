"""Inno Setup 发布配置的静态回归测试。"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image

from formulasnip import __version__


ROOT = Path(__file__).resolve().parents[1]
ISS = ROOT / "installer" / "FormulaSnip.iss"
BUILD_SCRIPT = ROOT / "installer" / "build_installer.ps1"


def test_installer_version_matches_application() -> None:
    script = ISS.read_text(encoding="utf-8-sig")

    match = re.search(r'#define AppVersion "([^"]+)"', script)
    assert match is not None
    assert match.group(1) == __version__


def test_installer_is_stable_per_user_onedir_package() -> None:
    script = ISS.read_text(encoding="utf-8-sig")

    assert '#define AppIdValue "{{7E1EE89E-2955-4EC2-84C3-E5E41ED3038C}"' in script
    assert "AppId={#AppIdValue}" in script
    assert r"DefaultDirName={localappdata}\Programs\{#AppName}" in script
    assert "PrivilegesRequired=lowest" in script
    assert r'Source: "..\dist\FormulaSnip\*"' in script
    assert "recursesubdirs" in script
    assert "createallsubdirs" in script
    assert r'Type: filesandordirs; Name: "{app}\_internal\runtime_sources"' in script


def test_installer_shortcuts_run_and_chinese_language() -> None:
    script = ISS.read_text(encoding="utf-8-sig")
    language = ROOT / "installer" / "languages" / "ChineseSimplified.isl"

    assert r'Name: "{group}\{#AppName}"' in script
    assert r'Name: "{autodesktop}\{#AppName}"' in script
    assert "Tasks: desktopicon" in script
    assert "postinstall" in script
    assert r'MessagesFile: "languages\ChineseSimplified.isl"' in script
    assert language.is_file()
    assert "LanguageName=简体中文" in language.read_text(encoding="utf-8-sig")


def test_installer_uses_multi_size_application_icon() -> None:
    icon_path = ROOT / "assets" / "FormulaSnip.ico"

    with Image.open(icon_path) as icon:
        sizes = icon.ico.sizes()

    assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= sizes
    assert r"SetupIconFile=..\assets\FormulaSnip.ico" in ISS.read_text(
        encoding="utf-8-sig"
    )


def test_build_script_checks_dist_compiles_and_hashes() -> None:
    script = BUILD_SCRIPT.read_text(encoding="utf-8-sig")

    assert "Find-Iscc" in script
    assert "ISCC.exe" in script
    assert r"dist\FormulaSnip" in script
    assert "encoder_model.onnx" in script
    assert "decoder_model.onnx" in script
    assert "Get-FileHash" in script
    assert "SHA-256" in script
