"""Check the colors in both native foreground preview paths."""
from pathlib import Path
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from measure_canopy_native_cleanup import to_image
from test_weekly_composed_tiles import pixels


def test_foreground_alpha():
    colors = ["#326498", "#32649800", "#32649830", "#32649861", "#326498ff"]
    runs = {i: [None, 2 * (i - 1), 0, 2, 3, color] for i, color in enumerate(colors, 1)}
    front = to_image(runs, 960)
    alpha_values = (255, 0, 48, 97, 255)
    assert [front.getpixel((2 * i, 0)) for i in range(5)] == [
        (50, 100, 152, alpha) for alpha in alpha_values
    ]
    assert front.getpixel((11, 0)) == (0, 0, 0, 0)
    backdrop = Image.new("RGBA", front.size, (20, 40, 60, 255))
    mixed = Image.alpha_composite(backdrop, front)
    assert mixed.getpixel((2, 0)) == (20, 40, 60, 255)
    assert mixed.getpixel((4, 0)) == (26, 51, 77, 255)
    assert mixed.getpixel((8, 0)) == (50, 100, 152, 255)
    black = Image.new("RGBA", front.size, "black")
    expected = Image.alpha_composite(black, front).convert("RGB")
    assert pixels(runs, 960).tobytes() == expected.tobytes()


if __name__ == "__main__":
    test_foreground_alpha()
    print("Native RGBA foreground and both composed previews passed")
