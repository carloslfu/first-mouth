"""Bundle a private, offline listening test with the two unedited clips."""

from base64 import b64encode
from pathlib import Path

from replay import load


def export():
    pilot, cold = Path("evidence/pilot"), Path("evidence/baseline")
    load(pilot)
    load(cold)
    text = Path("src/listen.html").read_text()
    for key, p in [
        ("AUDIO1", pilot / "15.wav"),
        ("AUDIO2", cold / "01.wav"),
        (
            "LETTERING",
            Path(
                "node_modules/@fontsource/space-grotesk/files/space-grotesk-latin-700-normal.woff2"
            ),
        ),
    ]:
        text = text.replace("@@" + key + "@@", b64encode(p.read_bytes()).decode())
    output = Path("output/listen.html")
    output.parent.mkdir(exist_ok=True)
    license_text = Path("node_modules/@fontsource/space-grotesk/LICENSE").read_text()
    output.write_text(
        text.replace(
            "</html>",
            '<script type="text/plain" id="font-license">'
            + license_text
            + "</script>\n</html>",
        )
    )
    print(output)


if __name__ == "__main__":
    export()
