from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from getpass import getpass
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

BASE_URL = "http://127.0.0.1:8766"

CARPETA = Path.home() / "QA_Evidencias"
CARPETA.mkdir(exist_ok=True)

fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

rutas_gestion = [
    "/gestion/corredores/",
    "/gestion/calendarios/",
    "/gestion/grupos/",
    "/strava/activities/",
    "/gestion/cumplimiento-hoy/"
]

ruta_actividad = "/gestion/actividad-usuarios/"

roles = [
    ("Administrador", True, True),
    ("Profesor", True, False),
    ("Corredor", False, False)
]

resultados = []


def comprobar_ruta(driver, ruta, permitido):
    # Consulta la ruta con la sesión autenticada.
    respuesta = driver.execute_async_script("""
        const ruta = arguments[0];
        const done = arguments[arguments.length - 1];

        fetch(ruta, {credentials: "same-origin"})
            .then(r => done({
                status: r.status,
                url: r.url
            }))
            .catch(e => done({error: String(e)}));
    """, ruta)

    estado = respuesta.get("status")
    destino = urlparse(respuesta.get("url", "")).path

    if permitido:
        correcto = estado == 200 and destino == ruta
    else:
        correcto = estado in (403, 404) or (
            estado == 200 and destino in (
                "/admin/login/",
                "/accounts/login/"
            )
        )

    print(f"{ruta}: HTTP {estado} - "
          f"{'OK' if correcto else 'FALLIDO'}")

    return correcto


for rol, acceso_admin, acceso_exclusivo in roles:

    print(f"\n--- Evaluando rol: {rol} ---")

    usuario = input("Usuario: ")
    password = getpass("Contraseña: ")

    driver = webdriver.Chrome()
    driver.maximize_window()
    wait = WebDriverWait(driver, 10)

    comprobaciones = []

    try:
        driver.get(BASE_URL + "/accounts/login/?next=/")

        wait.until(
            EC.visibility_of_element_located(
                (By.ID, "id_username")
            )
        ).send_keys(usuario)

        driver.find_element(
            By.ID, "id_password"
        ).send_keys(password)

        driver.find_element(
            By.CSS_SELECTOR, "button[type='submit']"
        ).click()

        wait.until(EC.url_to_be(BASE_URL + "/"))

        print("Inicio de sesión: OK")

        # Comprobar visibilidad del botón Admin.
        botones = driver.find_elements(
            By.CSS_SELECTOR, "a.btn-admin"
        )

        visible = any(b.is_displayed() for b in botones)
        correcto = visible == acceso_admin

        comprobaciones.append(correcto)

        print("Botón Admin:",
              "OK" if correcto else "FALLIDO")

        driver.save_screenshot(
            str(CARPETA / f"CP05_{rol}_HOME_{fecha}.png")
        )

        # Comprobar acceso al panel administrativo.
        comprobaciones.append(
            comprobar_ruta(
                driver, "/administracion/", acceso_admin
            )
        )

        # Verificar tarjetas administrativas.
        if acceso_admin:
            driver.get(BASE_URL + "/administracion/")

            tarjetas = wait.until(
                EC.presence_of_all_elements_located(
                    (By.CSS_SELECTOR, "a.admin-card")
                )
            )

            rutas_visibles = {
                urlparse(t.get_attribute("href")).path
                for t in tarjetas if t.is_displayed()
            }

            esperadas = set(rutas_gestion)

            if acceso_exclusivo:
                esperadas.add(ruta_actividad)

            correcto = rutas_visibles == esperadas
            comprobaciones.append(correcto)

            print("Tarjetas administrativas:",
                  "OK" if correcto else "FALLIDO")

            driver.save_screenshot(
                str(CARPETA / f"CP05_{rol}_PANEL_{fecha}.png")
            )

        # Comprobar autorización desde el servidor.
        for ruta in rutas_gestion:
            comprobaciones.append(
                comprobar_ruta(driver, ruta, acceso_admin)
            )

        comprobaciones.append(
            comprobar_ruta(
                driver, ruta_actividad, acceso_exclusivo
            )
        )

        comprobaciones.append(
            comprobar_ruta(
                driver, "/admin/", acceso_exclusivo
            )
        )

        aprobado = all(comprobaciones)

    except Exception as error:
        aprobado = False
        print(f"Error de ejecución: {error}")

        driver.save_screenshot(
            str(CARPETA / f"CP05_{rol}_ERROR_{fecha}.png")
        )

    finally:
        driver.quit()

    resultados.append(aprobado)

    print(f"{rol}: "
          f"{'APROBADO' if aprobado else 'FALLIDO'}")


print("\n--- RESULTADO FINAL ---")

for (rol, _, _), resultado in zip(roles, resultados):
    print(f"{rol}: "
          f"{'APROBADO' if resultado else 'FALLIDO'}")

print("\nCP-05:",
      "APROBADO" if all(resultados) else "FALLIDO")