"""
image_creator.py - Crea imágenes profesionales para señales de trading
Usa Unsplash para fondos + Pillow para diseño. 100% gratis.
"""
import io
import os
import requests
import logging
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from datetime import datetime
from config import (
    UNSPLASH_ACCESS_KEY, IMAGE_WIDTH, IMAGE_HEIGHT,
    OUTPUT_DIR, UNSPLASH_THEMES,
    BRAND_NAME, BRAND_TELEGRAM, BRAND_TAGLINE,
)

logger = logging.getLogger(__name__)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ─── PALETA DE COLORES ─────────────────────────────────────────────
COLORS = {
    "bg_dark":      (10,  14,  26),
    "bg_card":      (16,  22,  40),
    "bg_card2":     (20,  28,  50),
    "accent_green": (0,   255, 136),
    "accent_red":   (255, 59,  87),
    "accent_gold":  (255, 215, 0),
    "text_white":   (255, 255, 255),
    "text_muted":   (160, 170, 195),
    "text_dim":     (90,  100, 130),
    "border":       (40,  55,  90),
    "glass":        (255, 255, 255, 15),
    "overlay":      (10,  14,  26,  200),
}


def _hex_to_rgb(hex_color: str) -> tuple:
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def get_unsplash_background(category: str, width: int = IMAGE_WIDTH, height: int = IMAGE_HEIGHT) -> Image.Image | None:
    """
    Descarga una imagen de Unsplash como fondo.
    Plan gratuito: 50 req/hora → más que suficiente.
    """
    if not UNSPLASH_ACCESS_KEY:
        return None

    query = UNSPLASH_THEMES.get(category, UNSPLASH_THEMES["default"])
    url = (
        f"https://api.unsplash.com/photos/random"
        f"?query={requests.utils.quote(query)}"
        f"&orientation=squarish"
        f"&w={width}&h={height}"
    )
    headers = {"Authorization": f"Client-ID {UNSPLASH_ACCESS_KEY}"}

    try:
        r = requests.get(url, headers=headers, timeout=15)
        r.raise_for_status()
        img_url = r.json()["urls"]["regular"]
        img_r = requests.get(img_url, timeout=20)
        img_r.raise_for_status()
        img = Image.open(io.BytesIO(img_r.content)).convert("RGBA")
        img = img.resize((width, height), Image.LANCZOS)
        return img
    except Exception as e:
        logger.warning(f"Unsplash falló ({e}), usando fondo generado")
        return None


def create_gradient_background(width: int, height: int, color1: tuple, color2: tuple, color3: tuple = None) -> Image.Image:
    """Crea un fondo degradado de alta calidad."""
    img = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(img)

    for y in range(height):
        t = y / height
        if color3 and t > 0.5:
            t2 = (t - 0.5) * 2
            r = int(color2[0] * (1 - t2) + color3[0] * t2)
            g = int(color2[1] * (1 - t2) + color3[1] * t2)
            b = int(color2[2] * (1 - t2) + color3[2] * t2)
        else:
            t1 = t * (2 if color3 else 1)
            t1 = min(t1, 1.0)
            r = int(color1[0] * (1 - t1) + color2[0] * t1)
            g = int(color1[1] * (1 - t1) + color2[1] * t1)
            b = int(color1[2] * (1 - t1) + color2[2] * t1)

        draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

    return img


def load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    """Carga fuentes del sistema con fallback."""
    font_paths_bold = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    font_paths_regular = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]

    paths = font_paths_bold if bold else font_paths_regular
    for path in paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def draw_rounded_rect(draw: ImageDraw, xy: tuple, radius: int, fill: tuple, outline: tuple = None, width: int = 1):
    """Dibuja un rectángulo redondeado."""
    x0, y0, x1, y1 = xy
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill, outline=outline, width=width)


def draw_centered_text(draw: ImageDraw, y: int, text: str, font, color: tuple, width: int = IMAGE_WIDTH, shadow: bool = True):
    """Dibuja texto centrado con sombra opcional."""
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    x = (width - tw) // 2

    if shadow:
        draw.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 120))
    draw.text((x, y), text, font=font, fill=color)


def create_signal_image(signal: dict) -> str:
    """
    Crea una imagen profesional para una señal de trading.
    
    Returns:
        Ruta al archivo de imagen generado
    """
    W, H = IMAGE_WIDTH, IMAGE_HEIGHT
    direction  = signal["direction"]
    is_buy     = direction == "BUY"
    accent     = COLORS["accent_green"] if is_buy else COLORS["accent_red"]
    accent_hex = "#00FF88" if is_buy else "#FF3B57"

    # ── 1. FONDO ──────────────────────────────────────────────
    bg_img = get_unsplash_background(signal.get("category", "default"))

    if bg_img:
        # Oscurecer la imagen para que el texto sea legible
        enhancer = ImageEnhance.Brightness(bg_img.convert("RGB"))
        bg_img   = enhancer.enhance(0.25).convert("RGBA")
    else:
        # Fondo degradado si Unsplash no está disponible
        asset_color = _hex_to_rgb(signal.get("color", "#00FF88"))
        dark_color  = tuple(max(0, c // 6) for c in asset_color)
        bg_img = create_gradient_background(
            W, H,
            (8, 10, 20),
            dark_color,
            (5, 8, 18),
        )

    canvas = Image.new("RGBA", (W, H))
    canvas.paste(bg_img.convert("RGBA"), (0, 0))

    # ── 2. OVERLAY OSCURO ─────────────────────────────────────
    overlay = Image.new("RGBA", (W, H), (5, 8, 20, 210))
    canvas = Image.alpha_composite(canvas, overlay)

    draw = ImageDraw.Draw(canvas)

    # ── 3. LÍNEA SUPERIOR DE COLOR ─────────────────────────────
    draw.rectangle([0, 0, W, 8], fill=accent + (255,))

    # ── 4. HEADER - LOGO / BRAND ──────────────────────────────
    font_brand   = load_font(28, bold=True)
    font_small   = load_font(22)
    font_tiny    = load_font(18)
    font_medium  = load_font(34)
    font_large   = load_font(52, bold=True)
    font_xlarge  = load_font(76, bold=True)
    font_label   = load_font(24, bold=True)
    font_value   = load_font(30, bold=True)

    now_str = datetime.now().strftime("%d %b %Y  %H:%M UTC")
    draw.text((40, 30), f"⚡ {BRAND_NAME}", font=font_brand, fill=COLORS["text_white"])
    # Canal de Telegram visible en la imagen
    tg_bbox = draw.textbbox((0, 0), BRAND_TELEGRAM, font=font_brand)
    tg_w = tg_bbox[2] - tg_bbox[0]
    draw.text((W - tg_w - 40, 30), BRAND_TELEGRAM, font=font_brand, fill=accent)
    draw.text((40, 64), now_str, font=font_tiny, fill=COLORS["text_muted"])

    # Línea separadora
    draw.line([(40, 78), (W - 40, 78)], fill=COLORS["border"] + (200,), width=1)

    # ── 5. ASSET NAME + CATEGORÍA ─────────────────────────────
    cat_map = {
        "crypto": "CRIPTOMONEDA", "forex": "FOREX",
        "commodities": "MATERIA PRIMA", "stocks": "ACCIÓN",
        "indices": "ÍNDICE",
    }
    cat_label = cat_map.get(signal.get("category", ""), "MERCADO")
    asset_emoji = signal.get("emoji", "📊")

    # Badge de categoría
    draw_rounded_rect(draw, (40, 100, 260, 140), 20, fill=COLORS["bg_card2"] + (200,),
                      outline=COLORS["border"] + (180,), width=1)
    draw.text((70, 108), cat_label, font=font_small, fill=COLORS["text_muted"])

    # Nombre del activo
    asset_text = f"{asset_emoji}  {signal['display']}"
    draw.text((40, 152), asset_text, font=font_xlarge, fill=COLORS["text_white"])

    # Timeframe badge
    tf_text = f"⏱ {signal.get('timeframe', '4H')}"
    draw_rounded_rect(draw, (W - 200, 100, W - 40, 140), 20, fill=accent + (30,),
                      outline=accent + (120,), width=1)
    draw.text((W - 175, 108), tf_text, font=font_small, fill=accent)

    # ── 6. DIRECCIÓN (BUY / SELL) ─────────────────────────────
    dir_text   = f"{'🟢' if is_buy else '🔴'}  {'BUY  ▲' if is_buy else 'SELL ▼'}"
    dir_color  = accent

    # Caja grande de dirección
    draw_rounded_rect(draw, (40, 260, W - 40, 370), 24,
                      fill=accent + (18,), outline=accent + (140,), width=2)
    draw_centered_text(draw, 280, dir_text, font_xlarge, dir_color)

    # ── 7. PRECIOS ─────────────────────────────────────────────
    # Sección de precios - dos columnas
    section_y = 400
    draw.text((40, section_y), "💰  NIVELES DE PRECIO", font=font_medium, fill=COLORS["text_muted"])
    draw.line([(40, section_y + 44), (W - 40, section_y + 44)], fill=COLORS["border"] + (150,), width=1)

    price_y = section_y + 60
    col1_x  = 60
    col2_x  = W // 2 + 20

    entries = [
        ("📍 ENTRADA",  signal["format_entry"], COLORS["text_white"],  True),
        ("🎯 TP1",       signal["format_tp1"],   COLORS["accent_green"], False),
        ("🎯 TP2",       signal["format_tp2"],   COLORS["accent_green"], False),
        ("🛑 STOP LOSS", signal["format_sl"],    COLORS["accent_red"],   False),
    ]
    tp3_entry = ("🎯 TP3", signal.get("format_tp3", ""), COLORS["accent_green"], False)

    row_h = 80
    for i, (label, value, col, is_main) in enumerate(entries):
        x = col1_x if i % 2 == 0 else col2_x
        y = price_y + (i // 2) * row_h

        # Card de precio
        card_w = W // 2 - 80
        draw_rounded_rect(draw, (x - 15, y - 8, x + card_w, y + 58), 12,
                          fill=COLORS["bg_card"] + (180,) if not is_main else col + (15,),
                          outline=(COLORS["border"] if not is_main else col) + (100,), width=1)

        draw.text((x, y),      label, font=font_label, fill=COLORS["text_muted"])
        draw.text((x, y + 26), value, font=font_value, fill=col)

    # TP3 en fila aparte (solo VIP visual)
    tp3_y = price_y + row_h * 2
    draw_rounded_rect(draw, (col2_x - 15, tp3_y - 8, col2_x + W // 2 - 80, tp3_y + 58), 12,
                      fill=COLORS["bg_card"] + (180,), outline=COLORS["border"] + (100,), width=1)
    draw.text((col2_x, tp3_y),      tp3_entry[0], font=font_label, fill=COLORS["text_muted"])
    draw.text((col2_x, tp3_y + 26), tp3_entry[1], font=font_value, fill=tp3_entry[2])

    # ── 8. MÉTRICAS ────────────────────────────────────────────
    metrics_y = price_y + row_h * 2 + 85
    draw.line([(40, metrics_y - 10), (W - 40, metrics_y - 10)], fill=COLORS["border"] + (100,), width=1)

    metrics = [
        ("💪 FUERZA",    signal.get("strength", "FUERTE")),
        ("🎯 CONFIANZA", f"{signal.get('confidence', 75)}%"),
        ("⚖️  RIESGO/BEN", signal.get("risk_reward", "1:2")),
    ]

    met_w  = (W - 80) // 3
    for i, (ml, mv) in enumerate(metrics):
        mx = 40 + i * met_w
        draw_rounded_rect(draw, (mx, metrics_y, mx + met_w - 12, metrics_y + 70), 12,
                          fill=COLORS["bg_card2"] + (160,), outline=COLORS["border"] + (80,), width=1)
        draw.text((mx + 12, metrics_y + 6),  ml, font=font_tiny,  fill=COLORS["text_muted"])
        draw.text((mx + 12, metrics_y + 32), mv, font=font_medium, fill=accent)

    # ── 9. ANÁLISIS BREVE ──────────────────────────────────────
    analysis_y = metrics_y + 90
    reason     = signal.get("reason_emoji", "📊")
    short_txt  = signal.get("analysis_short", "Señal confirmada por múltiples indicadores técnicos.")

    draw_rounded_rect(draw, (40, analysis_y, W - 40, analysis_y + 80), 16,
                      fill=COLORS["bg_card"] + (150,), outline=accent + (50,), width=1)
    draw.text((60, analysis_y + 10), f"{reason}  ANÁLISIS:", font=font_tiny, fill=COLORS["text_muted"])

    # Truncar si es muy largo
    if len(short_txt) > 90:
        short_txt = short_txt[:87] + "..."
    draw.text((60, analysis_y + 36), short_txt, font=font_small, fill=COLORS["text_white"])

    # ── 10. FOOTER ────────────────────────────────────────────
    draw.line([(40, H - 70), (W - 40, H - 70)], fill=COLORS["border"] + (120,), width=1)
    footer_left  = "⚠️ Solo educativo. No es asesoramiento financiero."
    footer_right = f"📲 {BRAND_TELEGRAM}"
    draw.text((60,      H - 55), footer_left,  font=font_tiny, fill=COLORS["text_dim"])
    fr_bbox = draw.textbbox((0, 0), footer_right, font=font_tiny)
    fr_w = fr_bbox[2] - fr_bbox[0]
    draw.text((W - fr_w - 55, H - 55), footer_right, font=font_small, fill=accent)

    # Barra inferior de color
    draw.rectangle([0, H - 8, W, H], fill=accent + (255,))

    # ── 11. GUARDAR ───────────────────────────────────────────
    filename = f"{signal['display'].replace('/', '_')}_{direction}_{datetime.now().strftime('%Y%m%d_%H%M')}.png"
    filepath = os.path.join(OUTPUT_DIR, filename)

    final = canvas.convert("RGB")
    final.save(filepath, "PNG", quality=95)

    logger.info(f"  🖼️  Imagen guardada: {filepath}")
    return filepath


def create_summary_image(signals: list, title: str = "SEÑALES DEL DÍA") -> str:
    """
    Crea una imagen resumen con múltiples señales (para Facebook).
    Hasta 4 señales en una sola imagen 1080x1080.
    """
    W, H = IMAGE_WIDTH, IMAGE_HEIGHT
    canvas = Image.new("RGBA", (W, H), COLORS["bg_dark"] + (255,))
    draw   = ImageDraw.Draw(canvas)

    # Fondo degradado
    grad = create_gradient_background(W, H, (8, 12, 28), (15, 22, 45), (8, 12, 28))
    canvas = Image.alpha_composite(canvas, grad)
    draw   = ImageDraw.Draw(canvas)

    font_header = load_font(42, bold=True)
    font_title  = load_font(28, bold=True)
    font_body   = load_font(22)
    font_small  = load_font(18)
    font_tiny   = load_font(16)

    # Header
    draw.rectangle([0, 0, W, 8], fill=COLORS["accent_gold"] + (255,))
    draw_centered_text(draw, 25, f"⚡ {BRAND_NAME}", font_header, COLORS["accent_gold"])
    draw_centered_text(draw, 72, f"📊  {title}  —  {datetime.now().strftime('%d %b %Y')}", font_body, COLORS["text_muted"])
    draw_centered_text(draw, 100, f"📲 Únete: {BRAND_TELEGRAM}", font_small, COLORS["accent_green"])
    draw.line([(40, 120), (W - 40, 120)], fill=COLORS["border"] + (180,), width=2)

    if not signals:
        draw_centered_text(draw, H // 2, "Sin señales disponibles", font_title, COLORS["text_muted"])
    else:
        n   = min(len(signals), 4)
        row_h = (H - 170 - 80) // n

        for i, sig in enumerate(signals[:n]):
            is_buy = sig["direction"] == "BUY"
            accent = COLORS["accent_green"] if is_buy else COLORS["accent_red"]
            y = 135 + i * row_h

            # Card
            draw_rounded_rect(draw, (30, y + 5, W - 30, y + row_h - 8), 18,
                               fill=COLORS["bg_card"] + (200,),
                               outline=accent + (80,), width=1)

            # Dirección badge
            dir_text = "▲ BUY" if is_buy else "▼ SELL"
            draw_rounded_rect(draw, (50, y + 18, 160, y + 54), 14, fill=accent + (30,), outline=accent + (150,), width=1)
            draw.text((62, y + 24), dir_text, font=font_small, fill=accent)

            # Asset
            draw.text((175, y + 15), f"{sig['emoji']} {sig['display']}", font=font_title, fill=COLORS["text_white"])

            # Precios en línea
            prices_text = (
                f"📍 {sig['format_entry']}   "
                f"🎯 {sig['format_tp1']}   "
                f"🛑 {sig['format_sl']}"
            )
            draw.text((175, y + 52), prices_text, font=font_small, fill=COLORS["text_muted"])

            # Confianza
            conf_text = f"💪 {sig.get('confidence', 75)}%   ⚖️ {sig.get('risk_reward', '1:2')}   ⏱ {sig.get('timeframe', '4H')}"
            draw.text((50, y + row_h - 38), conf_text, font=font_tiny, fill=COLORS["text_dim"])

    # Footer
    draw.line([(40, H - 70), (W - 40, H - 70)], fill=COLORS["border"] + (100,), width=1)
    draw_centered_text(draw, H - 55, "⚠️ Solo educativo. No es asesoramiento financiero.", font_tiny, COLORS["text_dim"])
    draw.rectangle([0, H - 8, W, H], fill=COLORS["accent_gold"] + (255,))

    filename = f"summary_{datetime.now().strftime('%Y%m%d_%H%M')}.png"
    filepath = os.path.join(OUTPUT_DIR, filename)
    canvas.convert("RGB").save(filepath, "PNG", quality=95)
    logger.info(f"  🖼️  Resumen guardado: {filepath}")
    return filepath
