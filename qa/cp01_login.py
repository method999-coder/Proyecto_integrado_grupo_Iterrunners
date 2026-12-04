from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from getpass import getpass
from pathlib import Path
from datetime import datetime

# Dirección de la aplicación
BASE_URL = "http://127.0.0.1:8766/"

# Solicitar credenciales sin guardarlas en el código
usuario = input("Usuario corredor: ")
contrasena = getpass("Contraseña: ")

# Preparar la carpeta de evidencias
carpeta = Path.home() / "QA_Evidencias"
carpeta.mkdir(exist_ok=True)
fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

# Iniciar el navegador
driver = webdriver.Chrome()
wait = WebDriverWait(driver, 10)

try:
    # Abrir Iterrunners
    driver.maximize_window()
    driver.get(BASE_URL)

    # Completar el formulario
    wait.until(EC.visibility_of_element_located(
        (By.ID, "id_username")
    )).send_keys(usuario)

    driver.find_element(
        By.ID, "id_password"
    ).send_keys(contrasena)

    # Enviar el formulario
    driver.find_element(
        By.CSS_SELECTOR, 'button[type="submit"]'
    ).click()

    # Verificar la redirección
    wait.until(EC.url_to_be(BASE_URL))
    print("Redirección correcta: OK")

    # Verificar el título
    assert driver.title == "Inicio | Runners App"
    print("Título correcto: OK")

    # Verificar el calendario
    wait.until(EC.visibility_of_element_located(
        (By.XPATH, "//*[normalize-space(text())='Calendario de entrenamiento']")
    ))
    print("Calendario visible: OK")

    # Verificar la opción Mi grupo
    wait.until(EC.visibility_of_element_located(
        (By.XPATH, "//*[normalize-space(text())='Mi grupo']")
    ))
    print("Mi grupo visible: OK")

    # Guardar evidencia de aprobación
    driver.save_screenshot(
        str(carpeta / f"CP01_APROBADO_{fecha}.png")
    )

    print("CP-01: APROBADO")

except Exception as error:

    # Guardar evidencia del fallo
    driver.save_screenshot(
        str(carpeta / f"CP01_FALLIDO_{fecha}.png")
    )

    print("CP-01: FALLIDO")
    print(error)
    raise

finally:

    # Cerrar el navegador
    driver.quit()