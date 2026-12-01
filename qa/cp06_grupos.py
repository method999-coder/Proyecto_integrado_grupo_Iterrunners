
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from getpass import getpass
from pathlib import Path
from datetime import datetime

BASE_URL = "http://127.0.0.1:8766"
URL_GRUPOS = f"{BASE_URL}/gestion/grupos/"

fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

nombre_original = f"Grupo QA {fecha}"
nombre_editado = f"Grupo QA Editado {fecha}"

descripcion_original = "Grupo creado mediante Selenium"
descripcion_editada = "Descripcion modificada mediante Selenium"

carpeta = Path.home() / "QA_Evidencias"
carpeta.mkdir(exist_ok=True)

usuario = input("Usuario Profesor: ")
password = getpass("Contraseña: ")

driver = webdriver.Chrome()
driver.maximize_window()
wait = WebDriverWait(driver, 10)


def evidencia(etapa):
    archivo = carpeta / f"CP06_{etapa}_{fecha}.png"
    assert driver.save_screenshot(str(archivo))


def buscar_tarjeta(nombre):
    xpath = (
        "//div[contains(concat(' ', normalize-space(@class), ' '), "
        "' runner-card ')]"
        f"[.//*[normalize-space(text())='{nombre}']]"
    )
    return (By.XPATH, xpath)


def completar_formulario(nombre, descripcion):
    campo_nombre = wait.until(
        EC.visibility_of_element_located((By.ID, "id_nombre"))
    )
    campo_nombre.clear()
    campo_nombre.send_keys(nombre)

    campo_descripcion = driver.find_element(
        By.ID, "id_descripcion"
    )
    campo_descripcion.clear()
    campo_descripcion.send_keys(descripcion)

    driver.find_element(
        By.CSS_SELECTOR, 'form.form-card button[type="submit"]'
    ).click()


try:
    # 1. Inicio de sesión
    driver.get(f"{BASE_URL}/accounts/login/")

    wait.until(
        EC.visibility_of_element_located((By.ID, "id_username"))
    ).send_keys(usuario)

    driver.find_element(
        By.ID, "id_password"
    ).send_keys(password)

    driver.find_element(
        By.CSS_SELECTOR, 'button[type="submit"]'
    ).click()

    wait.until(EC.url_to_be(f"{BASE_URL}/"))
    print("Inicio de sesión: OK")

    # 2. Ingresar a gestión de grupos
    driver.get(URL_GRUPOS)

    wait.until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, "a.grupos-cta")
        )
    )

    assert not driver.find_elements(
        *buscar_tarjeta(nombre_original)
    )
    assert not driver.find_elements(
        *buscar_tarjeta(nombre_editado)
    )

    print("Acceso a gestión de grupos: OK")

    # 3. Crear grupo
    driver.find_element(
        By.CSS_SELECTOR, "a.grupos-cta"
    ).click()

    completar_formulario(
        nombre_original, descripcion_original
    )

    wait.until(EC.url_to_be(URL_GRUPOS))

    tarjeta = wait.until(
        EC.visibility_of_element_located(
            buscar_tarjeta(nombre_original)
        )
    )

    assert descripcion_original in tarjeta.text

    evidencia("CREACION")
    print("Creación del grupo: OK")

    # 4. Consultar y verificar persistencia
    driver.refresh()

    tarjeta = wait.until(
        EC.visibility_of_element_located(
            buscar_tarjeta(nombre_original)
        )
    )

    assert descripcion_original in tarjeta.text

    print("Consulta y persistencia del grupo: OK")

    # 5. Editar exclusivamente el grupo de prueba
    tarjeta.find_element(
        By.CSS_SELECTOR, 'a.btn-mini[href$="/editar/"]'
    ).click()

    campo = wait.until(
        EC.visibility_of_element_located((By.ID, "id_nombre"))
    )

    assert campo.get_attribute("value") == nombre_original

    completar_formulario(
        nombre_editado, descripcion_editada
    )

    wait.until(EC.url_to_be(URL_GRUPOS))

    tarjeta = wait.until(
        EC.visibility_of_element_located(
            buscar_tarjeta(nombre_editado)
        )
    )

    assert descripcion_editada in tarjeta.text
    assert not driver.find_elements(
        *buscar_tarjeta(nombre_original)
    )

    driver.refresh()

    tarjeta = wait.until(
        EC.visibility_of_element_located(
            buscar_tarjeta(nombre_editado)
        )
    )

    assert descripcion_editada in tarjeta.text

    evidencia("EDICION")
    print("Edición y persistencia de cambios: OK")

        # 6. Solicitar eliminación del grupo de prueba
    tarjeta.find_element(
        By.CSS_SELECTOR, "a.btn-mini.danger"
    ).click()

    boton_confirmar = (
        By.CSS_SELECTOR, 'button.btn-danger[type="submit"]'
    )

    wait.until(EC.element_to_be_clickable(boton_confirmar))

    assert nombre_editado in driver.find_element(
        By.TAG_NAME, "body"
    ).text

    evidencia("CONFIRMACION")
    print("Confirmación de eliminación: OK")

    # Cancelar eliminación
    driver.find_element(
        By.CSS_SELECTOR, "form a.page-cta"
    ).click()

    wait.until(EC.url_to_be(URL_GRUPOS))

    tarjeta = wait.until(
        EC.visibility_of_element_located(
            buscar_tarjeta(nombre_editado)
        )
    )

    evidencia("CANCELACION")
    print("Cancelación de eliminación: OK")

    # Solicitar nuevamente la eliminación
    tarjeta.find_element(
        By.CSS_SELECTOR, "a.btn-mini.danger"
    ).click()

    boton = wait.until(
        EC.element_to_be_clickable(boton_confirmar)
    )

    assert nombre_editado in driver.find_element(
        By.TAG_NAME, "body"
    ).text

    boton.click()

    # 7. Verificar eliminación
    wait.until(EC.url_to_be(URL_GRUPOS))

    assert not driver.find_elements(
        *buscar_tarjeta(nombre_editado)
    )

    driver.refresh()

    wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, "a.grupos-cta")
        )
    )

    assert not driver.find_elements(
        *buscar_tarjeta(nombre_editado)
    )

    evidencia("ELIMINACION")

    print("Eliminación del grupo: OK")
    print("Verificación posterior a la eliminación: OK")

    print("\nCP-06: APROBADO")

except Exception as error:
    print(f"\nError: {error}")
    print("CP-06: FALLIDO")
    print(f"Revisar si quedó creado: {nombre_original}")
    print(f"O si quedó editado: {nombre_editado}")

    try:
        evidencia("FALLIDO")
    except Exception:
        pass

    raise

finally:
    driver.quit()
