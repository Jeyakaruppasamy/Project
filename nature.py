import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter, ImageOps
import io
import textwrap

st.set_page_config(page_title="Nature Inspiration Poster", layout="wide")

# -------------------------
# Utilities: fonts & measuring
# -------------------------
def load_font_preferred(size):
    """Try a few common TTF fonts, fallback to default PIL font."""
    for name in ("DejaVuSans-Bold.ttf", "arial.ttf", "LiberationSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def measure_text(draw, text, font, spacing=4, stroke_width=0):
    """
    Measure a multiline text block's width/height.
    Uses multiline_textbbox when available (Pillow >= 8), otherwise falls back.
    """
    try:
        bbox = draw.multiline_textbbox((0, 0), text, font=font, spacing=spacing, stroke_width=stroke_width)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        return w, h
    except Exception:
        # Fallback: approximate by measuring lines individually
        lines = text.splitlines()
        widths = []
        heights = []
        for line in lines:
            try:
                b = draw.textbbox((0, 0), line, font=font, stroke_width=stroke_width)
                lw = b[2] - b[0]
                lh = b[3] - b[1]
            except Exception:
                lw, lh = draw.textsize(line, font=font)
            widths.append(lw)
            heights.append(lh)
        return max(widths) if widths else 0, sum(heights) + spacing * (len(lines) - 1)


def wrap_text_to_width(draw, text, font, max_width, spacing=4, stroke_width=0):
    """
    Wrap text into lines so each line fits inside max_width (pixel-based wrapping).
    Returns the multiline string (with '\n').
    """
    words = text.split()
    if not words:
        return ""
    lines = []
    current = words[0]
    for w in words[1:]:
        test = current + " " + w
        tw, _ = measure_text(draw, test, font, spacing=spacing, stroke_width=stroke_width)
        if tw <= max_width:
            current = test
        else:
            lines.append(current)
            current = w
    lines.append(current)
    return "\n".join(lines)


# -------------------------
# Core: draw quote with auto-fit
# -------------------------
def draw_quote_poster(
    image,
    quote,
    author,
    max_font_size,
    max_author_size,
    text_color,
    outline,
    outline_color,
    position,
    margin=60,
):
    """
    Draw quote + optional author onto image.
    - max_font_size: slider value; algorithm will choose largest font <= this that fits.
    - position: 'Top','Middle','Bottom','Left','Right'
    """
    draw = ImageDraw.Draw(image)
    w_img, h_img = image.size

    # area available for text depends on position
    if position in ("Left", "Right"):
        max_width_px = w_img - margin * 2 - 200  # give extra space for side paddings
        max_height_px = h_img - margin * 2
    else:
        max_width_px = w_img - margin * 2
        max_height_px = h_img - margin * 2

    # We will try font sizes descending from start_size downwards until text fits.
    # Start with the min between user slider and a reasonable upper cap based on image width.
    start_font = min(max_font_size, max(12, w_img // 3))

    # stroke width for outline drawing (if outline True)
    # using a small fraction of font (rounded)
    def stroke_for_font(s):
        return max(1, int(s * 0.04)) if outline else 0

    chosen_font_size = None
    chosen_author_size = None
    chosen_quote_block = ""
    chosen_font = None
    chosen_author_font = None
    chosen_spacing = None

    # Try font sizes from start_font down to 10
    for fs in range(start_font, 9, -2):
        font = load_font_preferred(fs)
        stroke_w = stroke_for_font(fs)
        spacing = max(4, int(fs * 0.08))

        # Wrap quote into lines that fit the pixel width
        quote_block = wrap_text_to_width(draw, quote, font, max_width_px, spacing=spacing, stroke_width=stroke_w)
        q_w, q_h = measure_text(draw, quote_block, font, spacing=spacing, stroke_width=stroke_w)

        # Author measurement
        if author and author.strip():
            # author font size scaled smaller (if user requested)
            a_start = min(max_author_size, max(10, fs // 2))
            author_font = load_font_preferred(a_start)
            a_stroke = stroke_for_font(a_start)
            a_spacing = max(2, int(a_start * 0.08))
            author_text = f"— {author.strip()}"
            a_w, a_h = measure_text(draw, author_text, author_font, spacing=a_spacing, stroke_width=a_stroke)
        else:
            a_w, a_h = 0, 0
            author_text = ""

        total_h = q_h + (a_h + 20 if author_text else 0)

        # If fits both width and height, select this size
        if q_w <= max_width_px and total_h <= max_height_px:
            chosen_font_size = fs
            chosen_author_size = a_start if author_text else None
            chosen_quote_block = quote_block
            chosen_font = font
            chosen_author_font = author_font if author_text else None
            chosen_spacing = spacing
            break

    # If no font found in loop, fall back to small size and re-wrap
    if chosen_font_size is None:
        fs = max(12, min(start_font, 40))
        chosen_font = load_font_preferred(fs)
        chosen_spacing = max(4, int(fs * 0.08))
        stroke_w = stroke_for_font(fs)
        chosen_quote_block = wrap_text_to_width(draw, quote, chosen_font, max_width_px, spacing=chosen_spacing, stroke_width=stroke_w)
        q_w, q_h = measure_text(draw, chosen_quote_block, chosen_font, spacing=chosen_spacing, stroke_width=stroke_w)
        if author and author.strip():
            chosen_author_font = load_font_preferred(max(10, fs // 2))
            a_w, a_h = measure_text(draw, f"— {author.strip()}", chosen_author_font)
        else:
            a_w, a_h = 0, 0

    # Recompute measurements for chosen fonts
    stroke_w = stroke_for_font(chosen_font.size if hasattr(chosen_font, "size") else 12)
    q_w, q_h = measure_text(draw, chosen_quote_block, chosen_font, spacing=chosen_spacing, stroke_width=stroke_w)
    if chosen_author_font:
        a_w, a_h = measure_text(draw, f"— {author.strip()}", chosen_author_font, spacing=max(2, int((chosen_author_font.size if hasattr(chosen_author_font, 'size') else 12) * 0.08)), stroke_width=stroke_for_font(chosen_author_font.size if hasattr(chosen_author_font, 'size') else 12))
    else:
        a_w, a_h = 0, 0
    total_h = q_h + (a_h + 20 if a_h else 0)

    # Choose x,y based on position
    if position == "Top":
        x = (w_img - q_w) // 2
        y = margin
    elif position == "Middle":
        x = (w_img - q_w) // 2
        y = (h_img - total_h) // 2
    elif position == "Bottom":
        x = (w_img - q_w) // 2
        y = h_img - total_h - margin
    elif position == "Left":
        x = margin
        y = (h_img - total_h) // 2
    elif position == "Right":
        x = w_img - q_w - margin
        y = (h_img - total_h) // 2
    else:
        x = (w_img - q_w) // 2
        y = (h_img - total_h) // 2

    # Draw outline using stroke parameter when supported (preferred)
    stroke_w = stroke_for_font(chosen_font.size if hasattr(chosen_font, "size") else 12)
    try:
        # try multiline_text with stroke (Pillow >= 8 supports stroke_width)
        if stroke_w > 0:
            draw.multiline_text((x, y), chosen_quote_block, font=chosen_font, fill=text_color,
                                spacing=chosen_spacing, align="center",
                                stroke_width=stroke_w, stroke_fill=outline_color)
        else:
            draw.multiline_text((x, y), chosen_quote_block, font=chosen_font, fill=text_color,
                                spacing=chosen_spacing, align="center")
    except Exception:
        # fallback manual outline (slower)
        if stroke_w > 0:
            for ox in range(-stroke_w, stroke_w + 1):
                for oy in range(-stroke_w, stroke_w + 1):
                    draw.multiline_text((x + ox, y + oy), chosen_quote_block, font=chosen_font, fill=outline_color, spacing=chosen_spacing)
        draw.multiline_text((x, y), chosen_quote_block, font=chosen_font, fill=text_color, spacing=chosen_spacing)

    # Draw author below
    if author and author.strip():
        ay = y + q_h + 20
        ax = (w_img - a_w) // 2 if position not in ("Left", "Right") else x
        # try stroke for author
        try:
            if stroke_w > 0 and chosen_author_font is not None:
                draw.text((ax, ay), f"— {author.strip()}", font=chosen_author_font, fill=text_color,
                          stroke_width=max(1, int(chosen_author_font.size * 0.04)), stroke_fill=outline_color)
            else:
                draw.text((ax, ay), f"— {author.strip()}", font=chosen_author_font, fill=text_color)
        except Exception:
            if stroke_w > 0 and chosen_author_font is not None:
                for ox in range(-1, 2):
                    for oy in range(-1, 2):
                        draw.text((ax + ox, ay + oy), f"— {author.strip()}", font=chosen_author_font, fill=outline_color)
            draw.text((ax, ay), f"— {author.strip()}", font=chosen_author_font, fill=text_color)

    return image


# -------------------------
# Streamlit UI
# -------------------------
st.title("🌿 Nature Inspiration Poster Generator")
st.write("Upload a nature image and convert it to a poster-style quote image.")

# Sidebar controls
st.sidebar.header("Image Enhancements")
brightness = st.sidebar.slider("Brightness", 0.5, 2.0, 1.0)
contrast = st.sidebar.slider("Contrast", 0.5, 2.0, 1.0)
sharpness = st.sidebar.slider("Sharpness", 0.5, 2.0, 1.0)
blur = st.sidebar.slider("Blur", 0.0, 5.0, 0.0)

st.sidebar.header("Frame")
border_size = st.sidebar.slider("Border size (px)", 0, 80, 0)
border_color = st.sidebar.color_picker("Border color", "#000000")

st.sidebar.header("Quote text")
quotes = [
    ("Colors are the smiles of nature.", "Leigh Hunt"),
    ("The best view comes after the hardest climb.", "Unknown"),
    ("Every sunset brings the promise of a new dawn.", "Ralph Waldo Emerson"),
    ("In the middle of every difficulty lies opportunity.", "Albert Einstein"),
    ("Keep your face always toward the sunshine—and shadows will fall behind you.", "Walt Whitman"),
    ("The Earth has music for those who listen.", "George Santayana"),
    ("The mountains are calling and I must go.", "John Muir"),
    ("Difficult roads often lead to beautiful destinations.", "Unknown"),
    ("Look deep into nature, and then you will understand everything better.", "Albert Einstein"),
    ("Adopt the pace of nature: her secret is patience.", "Ralph Waldo Emerson"),
]
selected = st.sidebar.selectbox("Pick a predefined quote", [q[0] for q in quotes])
selected_author = [q[1] for q in quotes][[q[0] for q in quotes].index(selected)]

custom_quote = st.sidebar.text_area("Or write your own quote", "")
custom_author = st.sidebar.text_input("Author name", "")

quote_text = custom_quote.strip() if custom_quote.strip() else selected
author_text = (custom_author.strip() if custom_author.strip() else selected_author)

st.sidebar.header("Text appearance")
max_font_size = st.sidebar.slider("Max Quote Font Size (px)", 30, 400, 150)
max_author_size = st.sidebar.slider("Max Author Font Size (px)", 16, 200, 48)
text_color = st.sidebar.color_picker("Text color", "#FFFFFF")
outline_color = st.sidebar.color_picker("Outline color", "#000000")
use_outline = st.sidebar.checkbox("Use text outline", True)
position = st.sidebar.selectbox("Text Position", ["Top", "Middle", "Bottom", "Left", "Right"])

# Image uploader
uploaded_file = st.file_uploader("Upload a nature image", type=["jpg", "jpeg", "png"])
if not uploaded_file:
    st.info("Upload a nature photo to begin. A sample will be used if you don't upload one.")
    # fallback sample
    image = Image.new("RGB", (1200, 800), color=(70, 130, 180))
    dr = ImageDraw.Draw(image)
    dr.polygon([(0, 600), (300, 300), (600, 600)], fill=(10, 60, 30))
else:
    image = Image.open(uploaded_file).convert("RGB")

# Apply enhancements
if brightness != 1.0:
    image = ImageEnhance.Brightness(image).enhance(brightness)
if contrast != 1.0:
    image = ImageEnhance.Contrast(image).enhance(contrast)
if sharpness != 1.0:
    image = ImageEnhance.Sharpness(image).enhance(sharpness)
if blur > 0:
    image = image.filter(ImageFilter.GaussianBlur(blur))

# Add border if requested
if border_size > 0:
    image = ImageOps.expand(image, border=border_size, fill=border_color)

# Make a copy and draw the quote
preview = image.copy()
preview = draw_quote_poster(
    preview,
    quote_text,
    author_text,
    max_font_size,
    max_author_size,
    text_color,
    use_outline,
    outline_color,
    position,
    margin=60,
)

st.image(preview, caption="Preview", use_container_width=True)

# Download button
buf = io.BytesIO()
preview.save(buf, format="PNG")
st.download_button("📥 Download Poster", data=buf.getvalue(), file_name="inspiration_poster.png", mime="image/png")
