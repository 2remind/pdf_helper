"""Microsoft Store 제출용 MSIX를 만든다. 앱마다 다른 값은 msix/app.json 에 있다.

원본: dev 저장소의 `# build`. 앱 저장소의 복사본은 직접 고치지 않고, 원본을 고친 뒤 `python "# build/sync.py"`로 넣는다.

사용법 (저장소 최상위에서):
  python tools/make_msix.py              # 제출용: msix/identity.json 값으로 만들고 서명하지 않는다(스토어가 서명).
  python tools/make_msix.py --test       # 로컬 설치 점검용: 임시 신원 + 자체 서명 인증서(build/msix/ 안 .cer)로 서명한다.
  python tools/make_msix.py --exe <경로>  # 기본 dist\\<exe> 대신 다른 exe를 담는다.

전제: 먼저 build.bat 으로 exe를 빌드해 두었고, Windows SDK(MakeAppx, SignTool)와 Pillow(아이콘 크기 변환)가 있다.
이 스크립트는 인증서를 PC의 인증서 저장소에 등록하지 않는다. --test 로 만든 MSIX를 설치하려면 사용자가 직접
build/msix/test_cert.cer 를 '신뢰할 수 있는 사람' 저장소에 등록해야 한다(끝에 안내를 출력한다).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "msix"  # 제출용 .msix만 둔다
WORK = ROOT / "build" / "msix"  # 작업 폴더와 점검용 산출물
APP = json.loads((ROOT / "msix" / "app.json").read_text(encoding="utf-8"))
ICON = ROOT / APP["icon"]
EXE_NAME = APP["exe"]
BG = APP["background"]
TEST_IDENTITY = {
    "name": APP["test_name"],
    "publisher": "CN=" + APP["test_name"].replace(".", ""),
    "publisher_display_name": "로컬 점검",
}

# (파일명, 가로, 세로)
ASSETS = [
    ("StoreLogo.png", 50, 50),
    ("Square44x44Logo.png", 44, 44),
    ("Square44x44Logo.targetsize-24_altform-unplated.png", 24, 24),
    ("Square44x44Logo.targetsize-256_altform-unplated.png", 256, 256),
    ("Square71x71Logo.png", 71, 71),
    ("Square150x150Logo.png", 150, 150),
    ("Square310x310Logo.png", 310, 310),
    ("Wide310x150Logo.png", 310, 150),
    ("SplashScreen.png", 620, 300),
]

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         {desktop_ns}IgnorableNamespaces="uap rescap{desktop}">
  <Identity Name="{name}" Publisher="{publisher}" Version="{version}" ProcessorArchitecture="x64"/>
  <Properties>
    <DisplayName>{display_name}</DisplayName>
    <PublisherDisplayName>{publisher_display_name}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
    <Description>{description}</Description>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0"/>
  </Dependencies>
  <Resources>
    <Resource Language="ko-KR"/>
  </Resources>
  <Applications>
    <Application Id="App" Executable="{exe}" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="{display_name}" Description="{description}"
                          BackgroundColor="{bg}"
                          Square150x150Logo="Assets\\Square150x150Logo.png"
                          Square44x44Logo="Assets\\Square44x44Logo.png">
        <uap:DefaultTile Wide310x150Logo="Assets\\Wide310x150Logo.png"
                         Square71x71Logo="Assets\\Square71x71Logo.png"
                         Square310x310Logo="Assets\\Square310x310Logo.png"/>
        <uap:SplashScreen Image="Assets\\SplashScreen.png"/>
      </uap:VisualElements>{extensions}
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust"/>
  </Capabilities>
</Package>
"""

DESKTOP_NS = 'xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"\n         '

STARTUP = """
      <Extensions>
        <desktop:Extension Category="windows.startupTask" Executable="{exe}" EntryPoint="Windows.FullTrustApplication">
          <desktop:StartupTask TaskId="{task}" Enabled="true" DisplayName="{display_name}"/>
        </desktop:Extension>
      </Extensions>"""


def msix_version(version: str) -> str:
    """x.y.z -> x.y.z.0 (스토어: 마지막 자리는 0)."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"버전은 x.y.z 형식이어야 합니다: {version!r}")
    return version + ".0"


def build_manifest(ident: dict, version: str) -> str:
    """AppxManifest.xml 내용. version은 x.y.z 형식(내부에서 4자리로 바꾼다)."""
    fields = {k: escape(str(v), {'"': "&quot;"}) for k, v in ident.items() if not k.startswith("_")}
    fields.setdefault("display_name", escape(APP["display_name"]))
    fields.setdefault("description", escape(APP["description"]))
    task = APP.get("startup_task")
    desktop = bool(task) or APP.get("desktop_namespace", False)
    extensions = STARTUP.format(exe=EXE_NAME, task=task, display_name=fields["display_name"]) if task else ""
    return MANIFEST.format(version=msix_version(version), bg=BG, exe=EXE_NAME, extensions=extensions,
                           desktop_ns=DESKTOP_NS if desktop else "", desktop=" desktop" if desktop else "", **fields)


def app_version() -> str:
    """버전의 원본 파일(app.json 의 version_file)에서 x.y.z를 읽는다."""
    source = (ROOT / APP["version_file"]).read_text(encoding="utf-8-sig")
    found = re.search(APP["version_pattern"], source, re.M)
    if not found:
        sys.exit(f"{APP['version_file']} 에서 버전을 찾지 못했습니다(msix/app.json 의 version_pattern).")
    return found.group(1)


def check_bundled_data(names) -> None:
    """exe에 꼭 있어야 할 파일이 없거나 넣으면 안 되는 형식이 들어 있으면 멈춘다(실명 자료가 스토어로 나가지 않게)."""
    rule = APP["exe_data"]
    names = list(names)
    missing = [n for n in rule["required"] if n not in names]
    banned = sorted(n for n in names if n.lower().endswith(tuple(rule["forbidden"])))
    if missing or banned:
        sys.exit(f"exe에 든 파일이 맞지 않습니다. 없는 파일: {', '.join(missing) or '없음'}, "
                 f"넣으면 안 되는 파일: {', '.join(banned) or '없음'}. 저장소 폴더를 확인한 뒤 build.bat 으로 다시 빌드하세요.")


def find_sdk_tool(name: str) -> Path:
    found = shutil.which(name)
    if found:
        return Path(found)
    for base in (Path(r"C:\Program Files (x86)\Windows Kits\10\bin"), Path(r"C:\Program Files\Windows Kits\10\bin")):
        hits = sorted(base.glob(f"*/x64/{name}.exe"), key=lambda p: [int(x) for x in re.findall(r"\d+", p.parent.parent.name)], reverse=True)
        if hits:
            return hits[0]
    sys.exit(f"{name}.exe 를 찾지 못했습니다. Windows SDK(Windows 10/11 SDK)를 설치하세요.")


def make_assets(dest: Path) -> None:
    from PIL import Image

    dest.mkdir(parents=True, exist_ok=True)
    with Image.open(ICON) as src:
        base = src.convert("RGBA")
    for fname, w, h in ASSETS:
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        if w >= 150 or fname == "SplashScreen.png":
            canvas.paste(Image.new("RGBA", (w, h), BG))
        side = int(min(w, h) * (0.6 if canvas.getpixel((0, 0))[3] else 0.95))
        icon = base.resize((side, side), Image.LANCZOS)
        canvas.alpha_composite(icon, ((w - side) // 2, (h - side) // 2))
        canvas.save(dest / fname)


def load_identity(test: bool) -> dict:
    if test:
        return dict(TEST_IDENTITY)
    path = ROOT / "msix" / "identity.json"
    if not path.exists():
        sys.exit("msix/identity.json이 없습니다. 파트너센터에서 예약한 제품 ID로 만드세요.")
    ident = json.loads(path.read_text(encoding="utf-8"))
    missing = [k for k in ("name", "publisher", "publisher_display_name") if not str(ident.get(k, "")).strip()]
    if missing:
        sys.exit("msix/identity.json 에 필수 값이 없습니다: " + ", ".join(missing))
    if "REPLACE" in ident.get("name", "") + ident.get("publisher", "") + ident.get("publisher_display_name", ""):
        sys.exit("msix/identity.json 의 REPLACE 값을 파트너센터의 제품 ID로 바꾼 뒤 다시 실행하세요.")
    return ident


def make_test_cert(publisher: str) -> Path:
    """로컬 점검용 자체 서명 인증서(pfx, cer)를 build/msix/ 에 만든다. PC의 인증서 저장소에는 남기지 않는다."""
    pfx = WORK / "test_cert.pfx"
    pfx.unlink(missing_ok=True)  # 서명 뒤 지우므로 보통 없다. 있으면 이전 것을 재사용하지 않고 새로 만든다.
    # New-SelfSignedCertificate 는 CurrentUser\My 에 임시로 만들므로, 내보낸 뒤 바로 지운다.
    ps = (
        f"$c = New-SelfSignedCertificate -Type Custom -Subject '{publisher}' -KeyUsage DigitalSignature "
        f"-FriendlyName '{Path(EXE_NAME).stem} local test' -CertStoreLocation 'Cert:\\CurrentUser\\My' "
        "-TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3','2.5.29.19={text}'); "
        "try { $pw = ConvertTo-SecureString -String 'test' -Force -AsPlainText; "
        f"Export-PfxCertificate -Cert $c -FilePath '{pfx}' -Password $pw | Out-Null; "
        f"Export-Certificate -Cert $c -FilePath '{WORK / 'test_cert.cer'}' | Out-Null }} "
        "finally { Remove-Item -LiteralPath (\"Cert:\\CurrentUser\\My\\\" + $c.Thumbprint) -DeleteKey -Force }"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    return pfx


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="로컬 설치 점검용(임시 신원 + 자체 서명)")
    ap.add_argument("--exe", default=str(ROOT / "dist" / EXE_NAME), help="담을 exe 경로(기본 dist\\<exe>)")
    args = ap.parse_args()

    exe = Path(args.exe)
    if not exe.exists():
        sys.exit(f"{exe} 가 없습니다. 먼저 build.bat 을 실행하세요.")
    if "exe_data" in APP:
        from PyInstaller.archive.readers import CArchiveReader
        check_bundled_data(CArchiveReader(str(exe)).toc)
    ident = load_identity(args.test)
    version = app_version()

    OUT.mkdir(parents=True, exist_ok=True)
    stage = WORK / "stage"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    shutil.copy2(exe, stage / EXE_NAME)
    for source, name in APP.get("files", {}).items():
        shutil.copy2(ROOT / source, stage / name)
    make_assets(stage / "Assets")
    (stage / "AppxManifest.xml").write_text(build_manifest(ident, version), encoding="utf-8")

    out = WORK if args.test else OUT
    out.mkdir(parents=True, exist_ok=True)
    msix = out / (APP["msix_name"].format(version=version) + ("-test" if args.test else "") + ".msix")
    msix.unlink(missing_ok=True)
    subprocess.run([str(find_sdk_tool("makeappx")), "pack", "/d", str(stage), "/p", str(msix), "/o"], check=True)

    if args.test:
        pfx = make_test_cert(ident["publisher"])
        try:
            subprocess.run([str(find_sdk_tool("signtool")), "sign", "/fd", "SHA256", "/f", str(pfx), "/p", "test", str(msix)], check=True)
        finally:
            pfx.unlink(missing_ok=True)  # 개인 키가 든 파일은 서명이 끝나면 남기지 않는다(점검용이라 비밀번호는 고정값)
        cer = WORK / "test_cert.cer"
        print("\n점검 설치 안내(이 스크립트는 인증서를 등록하지 않았습니다):")
        print(f"  등록: 관리자 PowerShell에서  Import-Certificate -FilePath '{cer}' -CertStoreLocation Cert:\\LocalMachine\\TrustedPeople")
        print(f"  설치: Add-AppxPackage '{msix}'")
        print(f"  제거: Get-AppxPackage {TEST_IDENTITY['name']} | Remove-AppxPackage  그리고  "
              f"Get-ChildItem Cert:\\LocalMachine\\TrustedPeople | ? Subject -eq '{TEST_IDENTITY['publisher']}' | Remove-Item")
    print(f"완료: {msix}")


if __name__ == "__main__":
    main()
