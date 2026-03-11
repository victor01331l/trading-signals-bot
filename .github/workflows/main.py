"""
main.py - Orquestador principal — comportamiento humano simulado
"""
import os, sys, logging, random, requests
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("trading_signals.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────
# COMENTARIO PERSONAL — generado por Groq, varía cada día
# ─────────────────────────────────────────────────────────────────

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

TONES = [
    "reflexivo y pausado, como alguien con experiencia que comparte sabiduría",
    "directo y seguro, como un trader profesional con años en el mercado",
    "educativo y cercano, como un mentor que explica a sus alumnos",
    "analítico y preciso, como alguien que estudió profundamente el mercado hoy",
    "motivador y positivo, como alguien que encontró una buena oportunidad",
    "cauteloso y prudente, como alguien que respeta el riesgo del mercado",
]

def generate_personal_comment(signals: list, no_signals: bool = False) -> str:
    """Genera comentario personal variado con Groq."""
    if not GROQ_API_KEY:
        return ""

    tone = random.choice(TONES)
    now  = datetime.now()
    dow  = ["lunes","martes","miércoles","jueves","viernes","sábado","domingo"][now.weekday()]

    if no_signals:
        prompt = (
            f"Eres un trader con 10 años de experiencia. Hoy es {dow}. "
            f"El mercado está lateral y sin tendencia clara. "
            f"Escribe UN párrafo corto (2-3 oraciones) con tono {tone}, "
            f"comentando qué ves en el mercado hoy y por qué prefieres esperar. "
            f"Usa primera persona. No uses hashtags. No menciones precios específicos. "
            f"Sé natural y humano, como si escribieras en tu página de Facebook."
        )
    else:
        activos = ", ".join([s["display"] for s in signals[:3]])
        dirs    = [("alcista" if s["direction"]=="BUY" else "bajista") for s in signals[:3]]
        resumen = ", ".join([f"{s['display']} {d}" for s,d in zip(signals[:3], dirs)])
        prompt  = (
            f"Eres un trader con 10 años de experiencia. Hoy es {dow}. "
            f"Encontraste señales en: {resumen}. "
            f"Escribe UN párrafo corto (2-3 oraciones) con tono {tone}, "
            f"compartiendo tu visión del mercado hoy de forma natural. "
            f"Usa primera persona. No digas 'compra' ni 'vende'. No uses hashtags. "
            f"Sé natural como si escribieras en tu página de Facebook."
        )

    try:
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": os.getenv("ANTHROPIC_API_KEY", ""),
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-haiku-4-5-20251001",
                "max_tokens": 150,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=15,
        )
        # Try Groq if Anthropic not configured
        if r.status_code != 200:
            raise Exception("Using Groq")
        return r.json()["content"][0]["text"].strip()
    except Exception:
        pass

    # Fallback: Groq
    try:
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": "llama-3.3-70b-versatile",
                "max_tokens": 150,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=15,
        )
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        logger.warning(f"Groq comment error: {e}")
        return ""


# ─────────────────────────────────────────────────────────────────
# POST SIN SEÑALES — análisis de mercado humano
# ─────────────────────────────────────────────────────────────────

def post_no_signals_to_facebook(rejected: list) -> bool:
    token   = os.getenv("FACEBOOK_PAGE_TOKEN","")
    page_id = os.getenv("FACEBOOK_PAGE_ID","")
    if not token or not page_id:
        return False

    now  = datetime.now()
    hour = now.hour
    greeting = "☀️ Buenos días" if hour < 12 else ("📊 Buenas tardes" if hour < 18 else "🌙 Buenas noches")

    sell_assets = [r["display"] for r in rejected if "SELL" in r.get("reason","")][:3]
    buy_assets  = [r["display"] for r in rejected if "BUY"  in r.get("reason","")][:3]

    personal = generate_personal_comment([], no_signals=True)

    lines = [
        f"{greeting}, traders 👋",
        f"🗓 {now.strftime('%d/%m/%Y')}",
        "━" * 35,
        "",
    ]

    if personal:
        lines += [f"💬 {personal}", ""]

    lines += ["🔍 Análisis completado — 20 activos revisados.", ""]

    if sell_assets:
        lines.append(f"🔴 Sesgo bajista en: {', '.join(sell_assets)}")
    if buy_assets:
        lines.append(f"🟢 Sesgo alcista en: {', '.join(buy_assets)}")
    if sell_assets or buy_assets:
        lines.append("")

    lines += [
        "⚠️ Sin confluencia suficiente para publicar señales hoy.",
        "La paciencia también es una estrategia.",
        "",
        "━" * 35,
        f"🔐 Señales VIP: {os.getenv('BRAND_TELEGRAM','@TuCanalVIP')}",
        "",
        "⚠️ Solo educativo. No es asesoramiento financiero.",
        "#Trading #AnálisisTécnico #Forex #Crypto",
    ]

    caption = "\n".join(lines)
    try:
        r = requests.post(
            f"https://graph.facebook.com/v19.0/{page_id}/feed",
            data={"message": caption, "access_token": token},
            timeout=30,
        )
        data = r.json()
        if "id" in data:
            logger.info(f"✅ Facebook post sin señales → {data['id']}")
            return True
        logger.error(f"❌ Facebook: {data.get('error',{}).get('message','')}")
        return False
    except Exception as e:
        logger.error(f"❌ Facebook exception: {e}")
        return False


def post_no_signals_telegram(rejected: list) -> bool:
    token   = os.getenv("TELEGRAM_BOT_TOKEN","")
    channel = os.getenv("TELEGRAM_FREE_CHANNEL","")
    if not token or not channel:
        return False

    now = datetime.now()
    text = (
        f"📊 <b>Análisis {now.strftime('%d/%m %H:%M')} UTC</b>\n\n"
        f"Revisamos el mercado — hoy no hay señales con confluencia suficiente.\n\n"
        f"Seguimos monitoreando. Te avisamos cuando haya oportunidad real. 🔔\n\n"
        f"<i>⚠️ Solo educativo. No es asesoramiento financiero.</i>"
    )
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": channel, "text": text, "parse_mode": "HTML"},
            timeout=20,
        )
        return r.json().get("ok", False)
    except Exception:
        return False


# ─────────────────────────────────────────────────────────────────
# ORQUESTADOR PRINCIPAL
# ─────────────────────────────────────────────────────────────────

def run():
    start = datetime.now()
    # Delay aleatorio 1-5 min — simula horario humano, no consume minutos extra
    import time
    delay = random.randint(60, 300)
    logger.info(f"⏱️ Esperando {delay}s para simular publicación humana...")
    time.sleep(delay)

    logger.info("=" * 60)
    logger.info("⚡ TRADING SIGNALS BOT — INICIANDO")
    logger.info(f"   {start.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    logger.info("=" * 60)

    from src.signal_engine import select_best_signals, get_rejection_summary
    from src.image_creator import create_signal_image, create_summary_image
    from src.facebook_publisher import publish_signals_to_facebook, build_caption_facebook
    from src.telegram_publisher import publish_to_free_channel, publish_to_vip_channel
    from config import SIGNALS_TELEGRAM_FREE_COUNT, SIGNALS_TELEGRAM_VIP_COUNT

    # Cantidad de señales FB varía entre 2 y 5 (comportamiento humano)
    n_facebook = random.randint(2, 5)
    logger.info(f"   Publicando {n_facebook} señales en Facebook hoy")

    # ── GENERAR SEÑALES ────────────────────────────────────────
    logger.info("\n📊 Generando señales...")
    fb_signals, vip_signals = select_best_signals(
        n_facebook=n_facebook,
        n_vip=SIGNALS_TELEGRAM_VIP_COUNT,
    )

    # ── SIN SEÑALES ────────────────────────────────────────────
    if not fb_signals and not vip_signals:
        logger.warning("⚠️ Sin señales — publicando análisis de mercado")
        rejected = get_rejection_summary()
        fb_ok = post_no_signals_to_facebook(rejected)
        tg_ok = post_no_signals_telegram(rejected)
        elapsed = (datetime.now() - start).seconds
        logger.info(f"✅ Post sin señales: FB={'OK' if fb_ok else 'FAIL'} TG={'OK' if tg_ok else 'FAIL'} | {elapsed}s")
        return

    free_signals = vip_signals[:SIGNALS_TELEGRAM_FREE_COUNT]
    logger.info(f"✅ {len(fb_signals)} FB | {len(free_signals)} TG | {len(vip_signals)} VIP")

    # ── COMENTARIO PERSONAL (varía cada día) ──────────────────
    personal_comment = generate_personal_comment(fb_signals)
    if personal_comment:
        logger.info(f"💬 Comentario personal generado")

    # ── CREAR IMÁGENES ─────────────────────────────────────────
    logger.info("\n🖼️  Creando imágenes...")
    os.makedirs("outputs", exist_ok=True)

    vip_images = []
    for sig in vip_signals:
        try:
            vip_images.append(create_signal_image(sig))
        except Exception as e:
            logger.error(f"Error imagen {sig['display']}: {e}")
            vip_images.append(None)

    valid           = [(s,i) for s,i in zip(vip_signals, vip_images) if i]
    vip_signals_ok  = [x[0] for x in valid]
    vip_images_ok   = [x[1] for x in valid]
    free_signals_ok = vip_signals_ok[:SIGNALS_TELEGRAM_FREE_COUNT]
    free_images_ok  = vip_images_ok[:SIGNALS_TELEGRAM_FREE_COUNT]

    summary_image = None
    try:
        summary_image = create_summary_image(fb_signals, title="SEÑALES DEL DÍA")
    except Exception as e:
        logger.error(f"Error resumen: {e}")

    # ── FACEBOOK (con comentario personal) ────────────────────
    logger.info("\n📘 Facebook...")
    if summary_image:
        # Inyectar comentario personal al inicio del caption
        from src.facebook_publisher import build_caption_facebook, post_photo_to_facebook
        caption = build_caption_facebook(fb_signals)
        if personal_comment:
            caption = f"💬 {personal_comment}\n\n" + caption
        post_photo_to_facebook(summary_image, caption)

    # ── TELEGRAM ──────────────────────────────────────────────
    logger.info("\n📲 Telegram gratis...")
    publish_to_free_channel(free_signals_ok, free_images_ok)

    logger.info("\n🔐 Telegram VIP...")
    publish_to_vip_channel(vip_signals_ok, vip_images_ok)

    elapsed = (datetime.now() - start).seconds
    logger.info(f"\n✅ COMPLETADO en {elapsed}s")


if __name__ == "__main__":
    run()
