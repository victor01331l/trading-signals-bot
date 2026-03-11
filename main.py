"""
main.py - Orquestador principal del sistema de señales de trading
"""
import os
import sys
import logging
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


def run():
    start = datetime.now()
    logger.info("=" * 60)
    logger.info("⚡ TRADING SIGNALS BOT — INICIANDO")
    logger.info(f"   {start.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    logger.info("=" * 60)

    from src.signal_engine import select_best_signals
    from src.image_creator import create_signal_image, create_summary_image
    from src.facebook_publisher import publish_signals_to_facebook
    from src.telegram_publisher import publish_to_free_channel, publish_to_vip_channel
    from config import (
        SIGNALS_FACEBOOK_COUNT,
        SIGNALS_TELEGRAM_FREE_COUNT,
        SIGNALS_TELEGRAM_VIP_COUNT,
    )

    # ── PASO 1: GENERAR SEÑALES ────────────────────────────────
    logger.info("\n📊 PASO 1: Generando señales con IA...")
    fb_signals, vip_signals = select_best_signals(
        n_facebook=SIGNALS_FACEBOOK_COUNT,
        n_vip=SIGNALS_TELEGRAM_VIP_COUNT,
    )

    if not fb_signals and not vip_signals:
        logger.warning("⚠️ No se generaron señales válidas hoy.")
        return

    free_signals = vip_signals[:SIGNALS_TELEGRAM_FREE_COUNT]
    logger.info(f"   ✅ {len(fb_signals)} señales Facebook")
    logger.info(f"   ✅ {len(free_signals)} señales Telegram gratis")
    logger.info(f"   ✅ {len(vip_signals)} señales Telegram VIP")

    # ── PASO 2: CREAR IMÁGENES ─────────────────────────────────
    logger.info("\n🖼️  PASO 2: Creando imágenes...")
    os.makedirs("outputs", exist_ok=True)

    vip_images = []
    for sig in vip_signals:
        try:
            path = create_signal_image(sig)
            vip_images.append(path)
        except Exception as e:
            logger.error(f"Error imagen {sig['display']}: {e}")
            vip_images.append(None)

    # Filtrar imágenes fallidas
    valid = [(s, i) for s, i in zip(vip_signals, vip_images) if i]
    vip_signals_ok = [x[0] for x in valid]
    vip_images_ok  = [x[1] for x in valid]
    free_signals_ok = vip_signals_ok[:SIGNALS_TELEGRAM_FREE_COUNT]
    free_images_ok  = vip_images_ok[:SIGNALS_TELEGRAM_FREE_COUNT]

    # Imagen resumen para Facebook
    summary_image = None
    try:
        summary_image = create_summary_image(fb_signals, title="SEÑALES DEL DÍA")
        logger.info(f"   ✅ Resumen: {summary_image}")
    except Exception as e:
        logger.error(f"Error resumen: {e}")

    # ── PASO 3: FACEBOOK ───────────────────────────────────────
    logger.info("\n📘 PASO 3: Publicando en Facebook...")
    if summary_image:
        ok = publish_signals_to_facebook(fb_signals, summary_image)
        logger.info("   ✅ Facebook OK" if ok else "   ❌ Facebook error")

    # ── PASO 4: TELEGRAM GRATIS ────────────────────────────────
    logger.info("\n📲 PASO 4: Telegram canal gratis...")
    n_free = publish_to_free_channel(free_signals_ok, free_images_ok)

    # ── PASO 5: TELEGRAM VIP ───────────────────────────────────
    logger.info("\n🔐 PASO 5: Telegram canal VIP...")
    n_vip = publish_to_vip_channel(vip_signals_ok, vip_images_ok)

    # ── RESUMEN ────────────────────────────────────────────────
    elapsed = (datetime.now() - start).seconds
    logger.info("\n" + "=" * 60)
    logger.info("✅ COMPLETADO")
    logger.info(f"   Tiempo: {elapsed}s")
    logger.info(f"   FB: {len(fb_signals)} | TG Gratis: {n_free} | TG VIP: {n_vip}")
    logger.info("=" * 60)


if __name__ == "__main__":
    run()
