"""Tag native 2:1 Cycles renders for local Photo Sphere viewers without recompression."""

from pathlib import Path
import struct, hashlib
import numpy as np
import cv2 as cv
from PIL import Image
from present import views, work, pano, look
from xml.sax.saxutils import escape
from xml.etree import ElementTree as ET


def tag(n, source, output):
    a = source.read_bytes()
    assert a[:2] == b"\xff\xd8" and a[-2:] == b"\xff\xd9"
    orig = Image.open(source)
    orig.verify()
    assert orig.size == (6144, 3072)
    assert b"http://ns.google.com/photos/1.0/panorama/" not in a[:65535]
    title, yaw, pitch, fov, mobile = pano[n - 22]
    heading = (146.21 + [-6, -6, -119, 182, 181][n - 22]) % 360
    props = dict(
        ProjectionType="equirectangular",
        UsePanoramaViewer="True",
        StitchingSoftware="Blender 5.3 Cycles",
        PoseHeadingDegrees=round(heading, 2),
        PosePitchDegrees=0,
        PoseRollDegrees=0,
        InitialViewHeadingDegrees=round(heading + yaw) % 360,
        InitialViewPitchDegrees=round(pitch),
        InitialViewRollDegrees=0,
        InitialHorizontalFOVDegrees=86,
        FullPanoWidthPixels=6144,
        FullPanoHeightPixels=3072,
        CroppedAreaImageWidthPixels=6144,
        CroppedAreaImageHeightPixels=3072,
        CroppedAreaLeftPixels=0,
        CroppedAreaTopPixels=0,
    )
    attrs = " ".join(f'GPano:{k}="{escape(str(v))}"' for k, v in props.items())
    xml = (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" xmlns:GPano="http://ns.google.com/photos/1.0/panorama/" '
        + attrs
        + "/>"
        '</rdf:RDF></x:xmpmeta>\n<?xpacket end="w"?>'
    ).encode("utf-8")
    ET.fromstring(xml)
    app1 = b"http://ns.adobe.com/xap/1.0/\x00" + xml
    # after JFIF / EXIF segments, before the quantisation tables
    off = 2
    while a[off : off + 2] in (b"\xff\xe0", b"\xff\xe1", b"\xff\xe2"):
        off += 2 + int.from_bytes(a[off + 2 : off + 4], "big")
    added = b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1
    result = a[:off] + added + a[off:]
    assert result[:off] + result[off + len(added) :] == a
    output.write_bytes(result)
    im = Image.open(output)
    assert im.size == orig.size
    assert "equirectangular" in str(im.getxmp())
    im.load()
    data = cv.imread(str(output))
    assert data.shape == (3072, 6144, 3)
    index = abs(data[:, 0].astype("f") - data[:, -1].astype("f")).mean()
    print(n, title, "seam whole image", round(float(index), 2), output.stat().st_size)
    crops = []
    for head, angle in [(0, pitch), (180, 16), (-91, 7), (89, 7), (4, 76), (-62, -72)]:
        crops.append(look(data, head, angle, 91, 410, 233))
    cv.imwrite(
        str(work / ("review%d.jpg" % n)),
        np.vstack([np.hstack(crops[:3]), np.hstack(crops[3:])]),
        [cv.IMWRITE_JPEG_QUALITY, 94],
    )


if __name__ == "__main__":
    import sys

    (views / "360").mkdir(parents=True, exist_ok=True)
    for n in list(map(int, sys.argv[1:])) or range(22, 27):
        name = f"pano_{n}.jpg"
        tag(n, work / "out360" / name, views / "360" / name)
