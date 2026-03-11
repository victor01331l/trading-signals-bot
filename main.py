"""
main.py - Orquestador principal del sistema de señales de trading
Ejecuta el flujo completo: generar señales → crear imágenes → publicar
"""
import os
import sys
import logging
from datetime import datetime

# Configurar logging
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
    """
    Flujo principal del bot de señales.
    1. Genera señales con IA (Claude) + análisis técnico
    2. Crea imágenes profesionales con Pillow + Unsplash
    3. Publica en Facebook (canal gratuito)
    4. Publica en Telegram canal gratis (3 señales)
    5. Publica en Telegram canal VIP (todas las señales)
    """
    start = datetime.now()
    logger.info("=" * 60)
    logger.info("⚡ TRADING SIGNALS BOT — INICIANDO")
    logger.info(f"   {start.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    logger.info("=" * 60)

    # Importaciones diferidas para permitir que el .env cargue primero
    from src.signal_engine import select_best_signals
    from src.image_creator    import create_signal_image, create_summary_image
    from src.facebook_publisher  import publish_signals_to_facebook
    from src.telegram_publisher  import (
        publish_to_free_channel,
        publish_to_vip_channel,
        publish_summary_message,
    )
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
        logger.error("❌ No se generaron señales. Saliendo.")
        return

    free_signals = vip_signals[:SIGNALS_TELEGRAM_FREE_COUNT]

    logger.info(f"   ✅ {len(fb_signals)} señales para Facebook")
    logger.info(f"   ✅ {len(free_signals)} señales para Telegram GRATIS")
    logger.info(f"   ✅ {len(vip_signals)} señales para Telegram VIP")

    # ── PASO 2: CREAR IMÁGENES ─────────────────────────────────
    logger.info("\n🖼️  PASO 2: Creando imágenes profesionales...")
    os.makedirs("outputs", exist_ok=True)

    # Imagen individual por señal (VIP)
    vip_images = []
    for sig in vip_signals:
        try:
            path = create_signal_image(sig)
            vip_images.append(path)
        except Exception as e:
            logger.error(f"Error creando imagen para {sig['display']}: {e}")
            vip_images.append(None)

    # Filtrar Nones
    valid_vip = [(s, i) for s, i in zip(vip_signals, vip_images) if i]
    vip_signals_clean  = [x[0] for x in valid_vip]
    vip_images_clean   = [x[1] for x in valid_vip]

    # Imágenes para canales free/facebook (subset)
    free_images = vip_images_clean[:SIGNALS_TELEGRAM_FREE_COUNT]
    free_sigs   = vip_signals_clean[:SIGNALS_TELEGRAM_FREE_COUNT]

    # Imagen resumen (para Facebook y Telegram gratis)
    summary_image = None
    try:
        summary_image = create_summary_image(fb_signals, title="SEÑALES DEL DÍA")
        logger.info(f"   ✅ Imagen resumen creada: {summary_image}")
    except Exception as e:
        logger.error(f"Error creando imagen resumen: {e}")

    # ── PASO 3: PUBLICAR EN FACEBOOK ───────────────────────────
    logger.info("\n📘 PASO 3: Publicando en Facebook...")
    if summary_image:
        ok = publish_signals_to_facebook(fb_signals, summary_image)
        if ok:
            logger.info("   ✅ Facebook: publicado correctamente")
        else:
            logger.error("   ❌ Facebook: error al publicar")
    else:
        logger.warning("   ⚠️ Sin imagen resumen para Facebook")

    # ── PASO 4: PUBLICAR EN TELEGRAM (GRATIS) ──────────────────
    logger.info("\n📲 PASO 4: Publicando en Telegram GRATIS...")
    n_free = publish_to_free_channel(free_sigs, free_images)

    # ── PASO 5: PUBLICAR EN TELEGRAM (VIP) ────────────────────
    logger.info("\n🔐 PASO 5: Publicando en Telegram VIP...")
    n_vip = publish_to_vip_channel(vip_signals_clean, vip_images_clean)

    # Resumen VIP al final
    if summary_image and vip_signals_clean:
        vip_summary = create_summary_image(
            vip_signals_clean[:8], title="🔐 RESUMEN VIP DEL DÍA"
        )
        publish_summary_message(vip_signals_clean, vip_summary, is_vip=True)

    # ── RESUMEN FINAL ──────────────────────────────────────────
    elapsed = (datetime.now() - start).seconds
    logger.info("\n" + "=" * 60)
    logger.info("✅ TRADING SIGNALS BOT — COMPLETADO")
    logger.info(f"   Tiempo: {elapsed}s")
    logger.info(f"   Señales FB:      {len(fb_signals)}")
    logger.info(f"   Señales TG Free: {n_free}")
    logger.info(f"   Señales TG VIP:  {n_vip}")
    logger.info("=" * 60)


if __name__ == "__main__":
    run()
