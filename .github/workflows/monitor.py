import os, re, sys
import requests
from playwright.sync_api import sync_playwright, TimeoutError as Timeout

URL = "https://agendamiento.dian.gov.co"
STEPS = [r"agendar\s+cita", r"persona\s+natural",
         r"v[ií]deo[\s-]*atenci[oó]n", r"devoluciones"]
NO_SLOTS = re.compile(r"No se encontraron especialidades", re.I)
API = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}"
CHAT = os.environ["TELEGRAM_CHAT_ID"]

def send(text, photo):
    with open(photo, "rb") as f:
        requests.post(f"{API}/sendPhoto", data={"chat_id": CHAT, "caption": text},
                      files={"photo": f}, timeout=30).raise_for_status()

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(locale="es-CO", timezone_id="America/Bogota",
                            viewport={"width": 390, "height": 844})
    try:
        page.goto(URL, timeout=60000)
        for step in STEPS:
            target = page.get_by_text(re.compile(rf"^\s*{step}\.?\s*$", re.I)).first
            target.click(timeout=30000)
            page.wait_for_timeout(2000)
        try:
            page.get_by_text(NO_SLOTS).wait_for(timeout=15000)
            print("Sin citas")
        except Timeout:
            page.screenshot(path="estado.png")
            send(f"Posible cita DIAN (Devoluciones): {URL}", "estado.png")
        # Prueba manual: manda la captura siempre
        if os.environ.get("TEST") == "true":
            page.screenshot(path="estado.png")
            send("Prueba del monitor", "estado.png")
    except Exception:
        page.screenshot(path="estado.png")
        if os.environ.get("TEST") == "true":
            send("El monitor falló en esta pantalla", "estado.png")
        raise
    finally:
        browser.close()
