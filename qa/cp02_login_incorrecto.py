from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from pathlib import Path
from datetime import datetime

BASE_URL = "http://127.0.0.1:8766/"

# Solicitar un usuario existente
usuario = input("Usuario registrado: ")

# Preparar las evidencias
carpeta = Path.home() / "QA_Evidencias"
carpeta.mkdir(exist_ok=True)
fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

driver = webdriver.Chrome()
wait = WebDriverWait(driver, 10)

try:
    # Abrir la aplicación
    driver.maximize_window()
    driver.get(BASE_URL)

    # Ingresar credenciales incorrectas
    wait.until(EC.visibility_of_element_located(
        (By.ID, "id_username")
    )).send_keys(usuario)

    driver.find_element(
        By.ID, "id_password"
    ).send_keys("ClaveIncorrecta_QA_2026!")

    driver.find_element(
        By.CSS_SELECTOR, 'button[type="submit"]'
    ).click()

    # Verificar el mensaje de error
    wait.until(EC.visibility_of_element_located(
        (By.XPATH, "//*[normalize-space(text())='Usuario o contraseña incorrectos.']")
    ))
    print("Mensaje de error visible: OK")

    # Verificar que permanece en el login
    assert "/accounts/login/" in driver.current_url
    print("Acceso rechazado: OK")

    # Verificar que el formulario continúa visible
    assert driver.find_element(
        By.ID, "id_username"
    ).is_displayed()
    print("Formulario de inicio visible: OK")

    # Guardar evidencia
    driver.save_screenshot(
        str(carpeta / f"CP02_APROBADO_{fecha}.png")
    )

    print("CP-02: APROBADO")

except Exception as error:
    driver.save_screenshot(
        str(carpeta / f"CP02_FALLIDO_{fecha}.png")
    )
    print("CP-02: FALLIDO")
    print(error)
    raise

finally:
    driver.quit()