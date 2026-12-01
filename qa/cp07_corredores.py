
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from getpass import getpass
from pathlib import Path
from datetime import datetime

BASE_URL = "http://127.0.0.1:8766"
URL_CORREDORES = BASE_URL + "/gestion/corredores/"

fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

usuario_qa = f"corredor_qa_{fecha}"
nombre = f"Corredor QA {fecha}"
nombre_editado = f"Corredor QA Editado {fecha}"
apellido = "Prueba"

grupo_inicial = "21K, A"
grupo_temporal = "Grupo QA Temporal"

carpeta = Path.home() / "QA_Evidencias"
carpeta.mkdir(exist_ok=True)

usuario = input("Usuario Profesor: ")
password = getpass("Contraseña: ")

driver = webdriver.Chrome()
driver.maximize_window()
wait = WebDriverWait(driver, 10)


def evidencia(etapa):
    driver.save_screenshot(
        str(carpeta / f"CP07_{etapa}_{fecha}.png")
    )


def campo(id_campo, valor):
    elemento = wait.until(
        EC.visibility_of_element_located((By.ID, id_campo))
    )
    elemento.clear()
    elemento.send_keys(valor)


def guardar():
    wait.until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, 'form button[type="submit"]')
        )
    ).click()


def buscar_tarjeta(nombre_completo):
    return (
        By.XPATH,
        f"//div[contains(concat(' ', normalize-space(@class), ' '), "
        f"' runner-card ')][.//*[normalize-space(text())="
        f"'{nombre_completo}']]"
    )


def tarjeta_corredor(nombre_completo):
    return wait.until(
        EC.visibility_of_element_located(
            buscar_tarjeta(nombre_completo)
        )
    )


def abrir_accion(nombre_completo, selector):
    tarjeta = tarjeta_corredor(nombre_completo)
    tarjeta.find_element(
        By.CSS_SELECTOR, "button.btn-menu"
    ).click()

    enlace = tarjeta.find_element(By.CSS_SELECTOR, selector)
    wait.until(EC.element_to_be_clickable(enlace)).click()


def seleccionar_grupo(selector, nombre_grupo):
    opciones = Select(
        wait.until(EC.visibility_of_element_located(selector))
    )

    coincidencias = [
        opcion for opcion in opciones.options
        if opcion.text.strip() == nombre_grupo
        or opcion.text.strip().startswith(nombre_grupo + " (")
    ]

    assert len(coincidencias) == 1, "Grupo no identificado"

    opciones.select_by_visible_text(coincidencias[0].text)


try:
    # 1. Inicio de sesión
    driver.get(BASE_URL + "/accounts/login/?next=/")

    campo("id_username", usuario)
    campo("id_password", password)
    guardar()

    wait.until(EC.url_to_be(BASE_URL + "/"))
    print("Inicio de sesión: OK")

    # 2. Gestión de corredores
    driver.get(URL_CORREDORES)

    wait.until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, 'a[href="/gestion/corredores/nuevo/"]')
        )
    ).click()

    print("Acceso a gestión de corredores: OK")

    # 3. Crear corredor ficticio
    campo("id_username", usuario_qa)
    campo("id_first_name", nombre)
    campo("id_last_name", apellido)

    campo("id_email", f"{usuario_qa}@example.com")
    campo("id_meta_actual", "Completar 10K")
    campo("id_mejor_marca", "55 minutos")

    seleccionar_grupo((By.ID, "id_grupo"), grupo_inicial)

    Select(
        driver.find_element(By.ID, "id_modalidad_ritmo")
    ).select_by_value("runners")

    guardar()

    # Verificar pantalla de creación exitosa
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//h1[normalize-space()='Corredor creado']")
        )
    )

    assert usuario_qa in driver.find_element(
        By.TAG_NAME, "body"
    ).text

    print("Generación de cuenta de corredor: OK")

    # Regresar al listado de corredores
    wait.until(
        EC.element_to_be_clickable(
            (By.LINK_TEXT, "Volver a corredores")
        )
    ).click()

    wait.until(EC.url_to_be(URL_CORREDORES))

    nombre_completo = f"{nombre} {apellido}"

    tarjeta = tarjeta_corredor(nombre_completo)
    assert grupo_inicial in tarjeta.text

    evidencia("CREACION")
    print("Creación y asignación inicial: OK")

    # 4. Consulta y persistencia
    driver.refresh()

    tarjeta = tarjeta_corredor(nombre_completo)
    assert grupo_inicial in tarjeta.text

    print("Consulta y persistencia: OK")

    # 5. Editar datos personales
    abrir_accion(nombre_completo, 'a[href$="/editar/"]')

    campo_usuario = wait.until(
    EC.visibility_of_element_located(
        (By.CSS_SELECTOR, 'input[type="text"][disabled]')
    )
)

    assert campo_usuario.get_attribute("value") == usuario_qa
    assert not campo_usuario.is_enabled()

    campo("id_first_name", nombre_editado)
    campo("id_meta_actual", "Completar 21K")

    guardar()

    wait.until(EC.url_to_be(URL_CORREDORES))

    nombre_completo = f"{nombre_editado} {apellido}"

    driver.refresh()
    tarjeta_corredor(nombre_completo)

    abrir_accion(nombre_completo, 'a[href$="/editar/"]')

    assert driver.find_element(
        By.ID, "id_meta_actual"
    ).get_attribute("value") == "Completar 21K"

    evidencia("EDICION")
    print("Edición y persistencia de datos: OK")

    # 6. Trasladar a otro grupo
    driver.get(URL_CORREDORES)

    abrir_accion(
        nombre_completo, 'a[href$="/asignar-grupo/"]'
    )

    seleccionar_grupo((By.NAME, "grupo"), grupo_temporal)

    guardar()

    wait.until(EC.url_to_be(URL_CORREDORES))
    driver.refresh()

    tarjeta = tarjeta_corredor(nombre_completo)
    assert grupo_temporal in tarjeta.text

    evidencia("TRASLADO")
    print("Traslado de grupo: OK")

    # 7. Retirar del grupo mediante Editar Usuario
    abrir_accion(nombre_completo, 'a[href$="/editar/"]')

    Select(
        driver.find_element(By.ID, "id_grupo")
    ).select_by_value("")

    guardar()

    wait.until(EC.url_to_be(URL_CORREDORES))
    driver.refresh()

    tarjeta = tarjeta_corredor(nombre_completo)
    assert "Sin grupo" in tarjeta.text

    evidencia("SIN_GRUPO")
    print("Retiro del grupo: OK")

    # 8. Verificar confirmación de eliminación
    abrir_accion(nombre_completo, "a.action-danger")

    confirmacion = wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, ".empty-state")
        )
    )

    assert nombre_completo in confirmacion.text

    evidencia("CONFIRMACION")
    print("Confirmación de eliminación: OK")

    # 9. Cancelar eliminación
    wait.until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, "form.app-form a.btn-mini")
        )
    ).click()

    wait.until(EC.url_to_be(URL_CORREDORES))
    tarjeta_corredor(nombre_completo)

    print("Cancelación de eliminación: OK")

    # 10. Eliminar exclusivamente al corredor ficticio
    abrir_accion(nombre_completo, "a.action-danger")

    confirmacion = wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, ".empty-state")
        )
    )

    assert nombre_completo in confirmacion.text
    assert fecha in confirmacion.text

    guardar()

    wait.until(EC.url_to_be(URL_CORREDORES))

    wait.until(
        EC.invisibility_of_element_located(
            buscar_tarjeta(nombre_completo)
        )
    )

    print("Eliminación del corredor: OK")

    # 11. Verificar eliminación después de recargar
    driver.refresh()

    wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, ".corredores-cta")
        )
    )

    assert not driver.find_elements(
        *buscar_tarjeta(nombre_completo)
    )

    evidencia("ELIMINACION")
    print("Verificación posterior a la eliminación: OK")

    print("\nCP-07: APROBADO")

except Exception as error:
    evidencia("FALLIDO")

    print(f"\nError: {error}")
    print("CP-07: FALLIDO")
    print(f"Revisar usuario de prueba: {usuario_qa}")
    raise

finally:
    driver.quit()
