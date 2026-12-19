from pathlib import Path
from PIL import Image, ImageDraw


def draw_icon(size):
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    s = size

    margin = max(1, int(s * 0.02))
    radius = int(s * 0.22)
    draw.rounded_rectangle(
        [margin, margin, s - margin, s - margin],
        radius=radius,
        fill=(74, 91, 232, 255),
    )

    pad = int(s * 0.22)
    top = int(s * 0.26)
    bottom = int(s * 0.74)
    frame_w = max(2, int(s * 0.055))
    draw.rectangle(
        [pad, top, s - pad, bottom],
        outline=(255, 255, 255, 255),
        width=frame_w,
    )

    m_y = bottom - frame_w
    draw.polygon([
        (int(s * 0.26), m_y),
        (int(s * 0.42), int(s * 0.50)),
        (int(s * 0.58), m_y),
    ], fill=(255, 255, 255, 255))

    sun_x = int(s * 0.60)
    sun_y = int(s * 0.34)
    sun_r = int(s * 0.06)
    draw.ellipse(
        [sun_x, sun_y, sun_x + sun_r * 2, sun_y + sun_r * 2],
        fill=(255, 255, 255, 255),
    )

    return img


def main():
    sizes = [16, 24, 32, 48, 64, 128, 256]
    base = draw_icon(256)
    out = Path(__file__).parent / 'icon.ico'
    base.save(out, format='ICO', sizes=[(s, s) for s in sizes])
    print(f'wrote {out}')


if __name__ == '__main__':
    main()
