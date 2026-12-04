
from datetime import datetime
from pathlib import Path
from getpass import getpass
import re

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


BASE = "http://127.0.0.1:8766"
FECHA = datetime.now().strftime("%Y%m%d_%H%M%S")

CARPETA = Path.home() / "QA_Evidencias"
CARPETA.mkdir(exist_ok=True)

DISTANCIA = "3100"
TIEMPO = "14:25"
RITMO_MIN = "06:10"
RITMO_MAX = "05:45"

profesor = None
corredor = None
control_id = None


def visible(driver, selector):
    return WebDriverWait(driver, 15).until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, selector)
        )
    )


def click(driver, selector):
    WebDriverWait(driver, 15).until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, selector)
        )
    ).click()


def evidencia(driver, nombre):
    archivo = CARPETA / f"CP10_{nombre}_{FECHA}.png"
    assert driver.save_screenshot(str(archivo))


def login(driver, usuario, password):
    driver.get(f"{BASE}/accounts/login/?next=/")

    visible(driver, "#id_username").send_keys(usuario)
    visible(driver, "#id_password").send_keys(password)

    click(driver, 'form.auth-form button[type="submit"]')

    WebDriverWait(driver, 15).until(
        EC.url_to_be(f"{BASE}/")
    )

    modales = driver.find_elements(By.ID, "birthdayModal")

    if any(modal.is_displayed() for modal in modales):
        click(driver, "#closeBirthday")

    WebDriverWait(driver, 15).until(
        EC.invisibility_of_element_located(
            (By.ID, "birthdayModal")
        )
    )


def escribir(driver, selector, valor):
    campo = visible(driver, selector)
    campo.clear()
    campo.send_keys(valor)

    assert campo.get_attribute("value") == valor


def verificar_vacio():
    WebDriverWait(corredor, 15).until(
        lambda d: any(
            "Aún no tienes ritmos Runners asignados."
            in elemento.text
            for elemento in d.find_elements(
                By.CSS_SELECTOR, ".ritmos-empty"
            )
        )
    )


def verificar_ritmos():
    assert visible(
        corredor, ".profile-username"
    ).text.strip() == "@usuarioPrueba"

    tabla = WebDriverWait(corredor, 15).until(
        EC.visibility_of_element_located((
            By.XPATH,
            "//div[contains(concat(' ', "
            "normalize-space(@class), ' '), "
            "' ritmos-table ')]"
            "[preceding-sibling::h3[1]"
            "[normalize-space(.)='Runners']]"
        ))
    )

    rango = tabla.find_element(
        By.CSS_SELECTOR, ".ritmo-row.r1 .col-rango"
    )

    assert rango.text.strip() == "06:10 - 05:45"

    tablas_control = corredor.find_elements(
        By.CSS_SELECTOR, ".ritmos-control-table"
    )

    assert any(
        DISTANCIA in tabla.text and TIEMPO in tabla.text
        for tabla in tablas_control
    )

    return rango


def obtener_control_id(formulario):
    accion = formulario.get_attribute("action")

    coincidencia = re.search(
        r"/ritmos/(\d+)/eliminar/$", accion
    )

    assert coincidencia, "No se pudo identificar el control."

    return coincidencia.group(1)


try:
    usuario_p = input("Usuario Profesor: ")
    password_p = getpass("Contraseña Profesor: ")

    usuario_c = input("Usuario Corredor: ")
    password_c = getpass("Contraseña Corredor: ")

    assert usuario_c == "usuarioPrueba", (
        "Utiliza exclusivamente el corredor de QA."
    )

    profesor = webdriver.Chrome()
    corredor = webdriver.Chrome()

    profesor.maximize_window()
    corredor.maximize_window()

    login(profesor, usuario_p, password_p)
    login(corredor, usuario_c, password_c)

    print("Inicio de ambas sesiones: OK")

    # Consulta inicial del Corredor

    click(corredor, "#userMenuBtn")

    click(
        corredor,
        '#userDropdown a[data-menu-item="perfil"]'
    )

    assert visible(
        corredor, ".profile-username"
    ).text.strip() == "@usuarioPrueba"

    verificar_vacio()

    print("Acceso al perfil del Corredor: OK")
    print("Estado inicial sin ritmos Runners: OK")

    # Acceso del Profesor

    profesor.get(f"{BASE}/administracion/")

    click(
        profesor,
        'a.admin-card[href="/gestion/corredores/"]'
    )

    tarjetas = profesor.find_elements(
        By.CSS_SELECTOR, ".runner-card"
    )

    coincidencias = [
        tarjeta for tarjeta in tarjetas
        if tarjeta.find_element(
            By.CSS_SELECTOR, ".runner-name"
        ).text.strip() == "usuario prueba"
        and "Grupo QA Temporal" in tarjeta.text
    ]

    assert len(coincidencias) == 1, (
        "No se identificó de forma única al corredor QA."
    )

    tarjeta = coincidencias[0]

    tarjeta.find_element(
        By.CSS_SELECTOR, "button.btn-menu"
    ).click()

    click(
        profesor,
        '.action-dropdown.active a[href$="/ritmos/crear/"]'
    )

    modalidad = visible(
        profesor, ".ritmo-type-switch a.blue"
    ).get_attribute("href")

    print("Modalidad activa:", modalidad)

    assert modalidad.endswith("?tipo=runners"), (
        "La modalidad actual no es Runners."
    )

    assert not profesor.find_elements(
        By.CSS_SELECTOR,
        '.ritmo-current-box form[action$="/eliminar/"]'
    ), "Existen controles previos. Se detiene la prueba."

    print("Modalidad Runners verificada: OK")
    print("Estado inicial del Profesor: OK")

    # Creación del control

    escribir(profesor, "#id_distancia_test_m", DISTANCIA)
    escribir(profesor, "#id_tiempo_test", TIEMPO)
    escribir(profesor, "#id_r1_min", RITMO_MIN)
    escribir(profesor, "#id_r1_max", RITMO_MAX)

    click(
        profesor,
        'form.ritmo-form .form-actions button[type="submit"]'
    )

    formulario = visible(
        profesor,
        '.ritmo-current-box form[action$="/eliminar/"]'
    )

    control_id = obtener_control_id(formulario)

    WebDriverWait(profesor, 15).until(
        lambda d: "Control de ritmos agregado correctamente."
        in d.find_element(By.TAG_NAME, "body").text
    )

    url_control = profesor.current_url

    print("Creación del control de ritmos: OK")
    print(f"ID del control creado: {control_id}")

    # Consulta desde el Corredor

    corredor.refresh()

    rango = verificar_ritmos()

    print("Visualización de ritmos personalizados: OK")

    corredor.execute_script(
        "arguments[0].scrollIntoView({block: 'center'});",
        rango
    )

    evidencia(corredor, "RITMOS_CORREDOR")

    # Persistencia

    corredor.refresh()
    verificar_ritmos()

    print("Persistencia de los ritmos asignados: OK")

    # Limpieza segura

    profesor.get(url_control)

    formulario = visible(
        profesor,
        '.ritmo-current-box form[action$="/eliminar/"]'
    )

    assert obtener_control_id(formulario) == control_id, (
        "El control actual no corresponde al creado por QA."
    )

    formulario.find_element(
        By.CSS_SELECTOR, 'button[type="submit"]'
    ).click()

    alerta = WebDriverWait(profesor, 10).until(
        EC.alert_is_present()
    )

    alerta.accept()

    WebDriverWait(profesor, 15).until(
        lambda d: "Control eliminado correctamente."
        in d.find_element(By.TAG_NAME, "body").text
    )

    corredor.refresh()
    verificar_vacio()

    print("Eliminación del control de prueba: OK")
    print("Restauración del estado inicial: OK")

    print("\nCP-10: APROBADO")

except Exception as error:
    print(f"\nError: {error}")
    print("CP-10: FALLIDO")
    print(f"Identificador de prueba: {FECHA}")
    print(f"ID del control creado: {control_id}")
    print("No se realizará limpieza automática tras el error.")

    if profesor:
        print("URL PROFESOR:", profesor.current_url)
        evidencia(profesor, "FALLIDO_PROFESOR")

    if corredor:
        print("URL CORREDOR:", corredor.current_url)
        evidencia(corredor, "FALLIDO_CORREDOR")

    raise

finally:
    if profesor:
        profesor.quit()

    if corredor:
        corredor.quit()
