import pytest
from PIL import Image, ImageChops

from support import ORIGINAL, RED_EDITION, font_file, macos_only, red_pixels

TEXT = "그 흐름 안에서 가능한 범위 안에서 진행하고자 합니다."
FONT_SIZE = 32
WIDTH, HEIGHT = 900, 80


def coretext_draw(path) -> Image.Image:
    import CoreText
    import Foundation
    import Quartz

    context = Quartz.CGBitmapContextCreate(
        None, WIDTH, HEIGHT, 8, 0, Quartz.CGColorSpaceCreateDeviceRGB(), Quartz.kCGImageAlphaNoneSkipLast
    )
    Quartz.CGContextSetRGBFillColor(context, 1, 1, 1, 1)
    Quartz.CGContextFillRect(context, Quartz.CGRectMake(0, 0, WIDTH, HEIGHT))
    url = Foundation.NSURL.fileURLWithPath_(str(path))
    font = CoreText.CTFontCreateWithFontDescriptor(CoreText.CTFontManagerCreateFontDescriptorsFromURL(url)[0], FONT_SIZE, None)
    attributes = {
        CoreText.kCTFontAttributeName: font,
        CoreText.kCTForegroundColorAttributeName: Quartz.CGColorCreateGenericRGB(0, 0, 0, 1),
    }
    string = Foundation.NSAttributedString.alloc().initWithString_attributes_(TEXT, attributes)
    Quartz.CGContextSetTextPosition(context, 16, 30)
    CoreText.CTLineDraw(CoreText.CTLineCreateWithAttributedString(string), context)
    image = Quartz.CGBitmapContextCreateImage(context)
    pixels = Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(image))
    return Image.frombuffer("RGBX", (WIDTH, HEIGHT), bytes(pixels), "raw", "RGBX", Quartz.CGImageGetBytesPerRow(image), 1).convert("RGB")


@macos_only
def test_coretext_draws_underlined_letters_like_the_original(edition):
    built, original = coretext_draw(font_file(edition, "ttf")), coretext_draw(ORIGINAL)
    assert ImageChops.difference(built, original).getbbox(), "no underline is drawn"
    _, top, _, bottom = original.convert("L").point(lambda luma: 255 * (luma < 128)).getbbox()
    letters = (0, top, WIDTH, bottom)
    changed = ImageChops.difference(built.crop(letters), original.crop(letters)).getbbox()
    assert changed is None, f"underlined letters are drawn differently from the original font, at {changed}"
    underline = built.crop((0, bottom, WIDTH, HEIGHT))
    in_red = red_pixels(underline).getbbox()
    in_text_color = underline.getchannel("R").point(lambda red: 255 * (red < 128)).getbbox()
    if edition == RED_EDITION:
        assert in_red and not in_text_color, "part of the underline is not red"
    else:
        assert in_text_color and not in_red, "the underline is not in the text color"
