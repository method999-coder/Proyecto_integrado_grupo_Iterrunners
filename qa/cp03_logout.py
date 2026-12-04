from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from getpass import getpass
from pathlib import Path
from datetime import datetime

BASE_URL = "http://127.0.0.1:8766/"

# Solicitar credenciales
usuario = input("Usuario registrado: ")
contrasena = getpass("Contraseña: ")

# Preparar carpeta de evidencias
carpeta = Path.home() / "QA_Evidencias"
carpeta.mkdir(exist_ok=True)
fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

driver = webdriver.Chrome()
wait = WebDriverWait(driver, 10)

try:
    # Abrir la aplicación
    driver.maximize_window()
    driver.get(BASE_URL)

    # Iniciar sesión
    wait.until(EC.visibility_of_element_located(
        (By.ID, "id_username")
    )).send_keys(usuario)

    driver.find_element(
        By.ID, "id_password"
    ).send_keys(contrasena)

    driver.find_element(
        By.CSS_SELECTOR, 'button[type="submit"]'
    ).click()

    wait.until(EC.url_to_be(BASE_URL))
    print("Inicio de sesión: OK")

    # Abrir menú del usuario
    wait.until(EC.element_to_be_clickable(
        (By.ID, "userMenuBtn")
    )).click()
    print("Menú del usuario: OK")

    # Presionar Cerrar sesión
    wait.until(EC.element_to_be_clickable(
        (By.CSS_SELECTOR, 'button[data-menu-item="logout"]')
    )).click()

    # Verificar redirección al login
    wait.until(EC.url_contains("/accounts/login/"))

    wait.until(EC.visibility_of_element_located(
        (By.ID, "id_username")
    ))
    print("Cierre de sesión y redirección: OK")

    # Intentar acceder nuevamente al inicio
    driver.get(BASE_URL)

    # Verificar que el acceso esté bloqueado
    wait.until(EC.url_contains("/accounts/login/"))

    wait.until(EC.visibility_of_element_located(
        (By.ID, "id_username")
    ))
    print("Acceso posterior al cierre bloqueado: OK")

    # Guardar evidencia
    driver.save_screenshot(
        str(carpeta / f"CP03_APROBADO_{fecha}.png")
    )

    print("CP-03: APROBADO")

except Exception as error:
    driver.save_screenshot(
        str(carpeta / f"CP03_FALLIDO_{fecha}.png")
    )
    print("CP-03: FALLIDO")
    print(error)
    raise

finally:
    driver.quit()