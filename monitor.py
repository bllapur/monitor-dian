import os, re, sys
import requests
from playwright.sync_api import sync_playwright, TimeoutError as Timeout

URL = "https://agendamiento.dian.gov.co"
STEPS = [r"agendar\s*cita", r"persona\s*natural",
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
    paso = "carga inicial"
    try:
        page.goto(URL, timeout=120000)
        def find(step):
            rx = re.compile(rf"^\s*{step}\.?\s*$", re.I)
            return page.get_by_text(rx).locator("visible=true").first

        for i, step in enumerate(STEPS):
            paso = f"paso {i + 1} ({step})"
            try:
                find(step).wait_for(timeout=60000)
            except Timeout:
                if i > 0:
                    raise
                page.reload(timeout=60000)
                find(step).wait_for(timeout=90000)
            page.wait_for_timeout(5000)  # la página tarda en activar los botones
            for intento in range(2):
                print(paso, "intento", intento + 1, flush=True)
                find(step).click(timeout=15000)
                if i == len(STEPS) - 1:
                    break
                try:
                    find(STEPS[i + 1]).wait_for(timeout=90000)
                    break  # el clic funcionó
                except Timeout:
                    if intento == 1 or not find(step).is_visible():
                        raise
        try:
            page.get_by_text(NO_SLOTS).wait_for(timeout=60000)
            print("Sin citas")
        except Timeout:
            page.screenshot(path="estado.png", full_page=True)
            send(f"Posible cita DIAN (Devoluciones): {URL}", "estado.png")
        # Prueba manual: manda la captura siempre
        if os.environ.get("TEST") == "true":
            page.screenshot(path="estado.png", full_page=True)
            send("Prueba del monitor", "estado.png")
    except Exception:
        page.screenshot(path="estado.png", full_page=True)
        if os.environ.get("TEST") == "true":
            send(f"Falló en {paso}", "estado.png")
        raise
    finally:
        browser.close()
