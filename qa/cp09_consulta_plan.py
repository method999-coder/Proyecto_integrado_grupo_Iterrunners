
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from getpass import getpass
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse, parse_qs, urlencode

BASE_URL = "http://127.0.0.1:8766"
GRUPO = "Grupo QA Temporal"

MES = "2027-01"
FECHA_ENTRENO = "2027-01-15"
FECHA_DESCANSO = "2027-01-16"

fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

TITULO = f"CP09-{fecha} Rodaje QA"
DESCRIPCION = "30 minutos suaves"

TITULO_EDITADO = f"CP09-{fecha} Rodaje actualizado"
DESCRIPCION_EDITADA = "40 minutos suaves"

carpeta = Path.home() / "QA_Evidencias"
carpeta.mkdir(exist_ok=True)

usuario_profesor = input("Usuario Profesor: ")
clave_profesor = getpass("Contraseña Profesor: ")

usuario_corredor = input("Usuario Corredor: ")
clave_corredor = getpass("Contraseña Corredor: ")

profesor = None
corredor = None

observaciones = []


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


def campo(driver, selector, valor):
    elemento = visible(driver, selector)
    elemento.clear()
    elemento.send_keys(valor)


def evidencia(driver, etapa):
    ruta = carpeta / f"CP09_{etapa}_{fecha}.png"

    if not driver.save_screenshot(str(ruta)):
        raise RuntimeError(
            f"No se pudo guardar la evidencia: {ruta}"
        )


def parametros(driver):
    return parse_qs(
        urlparse(driver.current_url).query
    )


def esperar_parametro(driver, nombre, valor):
    WebDriverWait(driver, 15).until(
        lambda d: parametros(d).get(nombre) == [valor]
    )

def cerrar_modal_cumpleanos(driver):
    modales = driver.find_elements(
        By.ID, "birthdayModal"
    )

    if any(modal.is_displayed() for modal in modales):
        click(driver, "button#closeBirthday")
        print("Modal de cumpleaños cerrado: OK")

    WebDriverWait(driver, 15).until(
        EC.invisibility_of_element_located(
            (By.ID, "birthdayModal")
        )
    )

def login(driver, usuario, password):
    driver.get(
        BASE_URL + "/accounts/login/?next=/"
    )

    campo(driver, "#id_username", usuario)
    campo(driver, "#id_password", password)

    click(
        driver,
        'form.auth-form button[type="submit"]'
    )

    WebDriverWait(driver, 15).until(
        EC.url_to_be(BASE_URL + "/")
    )

    cerrar_modal_cumpleanos(driver)


def celda(driver, fecha_dia):
    return visible(
        driver,
        f'a.cal-cell[href$="&date={fecha_dia}"]'
    )


def verificar_grupo():
    grupo_visible = visible(
        corredor,
        ".cal-title .cal-sub"
    ).text.strip()

    assert grupo_visible == GRUPO, (
        f"Grupo esperado: {GRUPO}. "
        f"Grupo obtenido: {grupo_visible}"
    )


def verificar_mes_vacio(driver):
    visible(driver, "a.cal-cell")

    registros = driver.find_elements(
        By.CSS_SELECTOR,
        "a.cal-cell .cal-item"
    )

    assert not registros, (
        "El mes contiene entrenamientos existentes. "
        "Se detiene la prueba para proteger los datos."
    )


def abrir_mes_corredor(mes):
    corredor.get(
        BASE_URL + "/calendario/?m=" + mes
    )

    esperar_parametro(corredor, "m", mes)
    verificar_grupo()
    visible(corredor, "a.cal-cell")


def navegar_mes(indice, mes_esperado):
    enlaces = corredor.find_elements(
        By.CSS_SELECTOR,
        ".cal-top a.cal-nav"
    )

    assert len(enlaces) >= 2

    enlaces[indice].click()

    esperar_parametro(
        corredor, "m", mes_esperado
    )

    verificar_grupo()
    visible(corredor, "a.cal-cell")


def seleccionar_dia(fecha_dia):
    celda(corredor, fecha_dia).click()

    esperar_parametro(
        corredor, "date", fecha_dia
    )

    visible(corredor, ".cal-detail")

    assert "selected" in (
        celda(corredor, fecha_dia)
        .get_attribute("class")
        .split()
    )


def verificar_entrenamiento(titulo, descripcion):
    verificar_grupo()

    elemento = celda(
        corredor, FECHA_ENTRENO
    )

    assert elemento.find_element(
        By.CSS_SELECTOR,
        ".cal-item-title"
    ).text.strip() == titulo

    assert visible(
        corredor,
        ".cal-detail .detail-name"
    ).text.strip() == titulo

    assert descripcion in visible(
        corredor,
        ".cal-detail .detail-desc"
    ).text

    badge = WebDriverWait(corredor, 15).until(
        EC.presence_of_element_located(
            (By.CSS_SELECTOR, ".cal-detail .detail-badge")
        )
    )

    assert badge.get_attribute(
        "textContent"
    ).strip().lower() == "entrenamiento"

    print("Tipo de entrenamiento en HTML: OK")


def abrir_mes_profesor():
    consulta = urlencode({
        "grupo": grupo_id,
        "month": 1,
        "year": 2027
    })

    profesor.get(
        BASE_URL
        + "/gestion/calendarios/?"
        + consulta
    )

    assert GRUPO in visible(
        profesor,
        ".cal-title .cal-sub"
    ).text

    assert parametros(profesor).get(
        "grupo"
    ) == [grupo_id]

    visible(profesor, "a.cal-cell")


def guardar_entrenamiento(titulo, descripcion):
    abrir_mes_profesor()

    celda(profesor, FECHA_ENTRENO).click()

    click(profesor, "a.cal-edit-btn")

    Select(
        visible(profesor, "#id_modalidad")
    ).select_by_value("runners")

    Select(
        visible(profesor, "#id_tipo")
    ).select_by_value("entreno")

    campo(profesor, "#id_titulo", titulo)
    campo(profesor, "#id_descripcion", descripcion)

    click(
        profesor,
        'form.form-card[method="post"] '
        '.form-actions button[type="submit"]'
    )

    WebDriverWait(profesor, 15).until(
        EC.url_contains("/gestion/calendarios/?")
    )

    assert parametros(profesor).get(
        "grupo"
    ) == [grupo_id]

    assert visible(
        profesor,
        ".cal-detail .detail-name"
    ).text.strip() == titulo


def limpiar_datos_qa():
    abrir_mes_profesor()

    registros = profesor.find_elements(
        By.CSS_SELECTOR,
        "a.cal-cell .cal-item"
    )

    # Solo se permite borrar si existe
    # exclusivamente el entrenamiento de esta prueba.
    assert len(registros) == 1

    elemento = celda(
        profesor, FECHA_ENTRENO
    )

    assert elemento.find_element(
        By.CSS_SELECTOR,
        ".cal-item-title"
    ).text.strip() == TITULO_EDITADO

    formulario = visible(
        profesor,
        'form[action="/gestion/calendarios/borrar-mes/"]'
    )

    assert formulario.find_element(
        By.NAME, "grupo"
    ).get_attribute("value") == grupo_id

    assert formulario.find_element(
        By.NAME, "month"
    ).get_attribute("value") == "1"

    assert formulario.find_element(
        By.NAME, "year"
    ).get_attribute("value") == "2027"

    click(
        profesor,
        'form[action="/gestion/calendarios/borrar-mes/"] '
        'button[type="submit"]'
    )

    alerta = WebDriverWait(profesor, 15).until(
        EC.alert_is_present()
    )

    mensaje = alerta.text

    if (
        GRUPO not in mensaje
        or "enero" not in mensaje.lower()
        or "2027" not in mensaje
    ):
        alerta.dismiss()
        raise AssertionError(
            "Confirmación de borrado inesperada"
        )

    alerta.accept()

    assert "Se borraron" in visible(
        profesor,
        ".messages-wrap .msg-success"
    ).text

    abrir_mes_profesor()
    verificar_mes_vacio(profesor)


try:
    profesor = webdriver.Chrome()
    profesor.maximize_window()

    corredor = webdriver.Chrome()
    corredor.maximize_window()

    # 1. Iniciar sesiones independientes
    login(
        profesor,
        usuario_profesor,
        clave_profesor
    )

    login(
        corredor,
        usuario_corredor,
        clave_corredor
    )

    print("Inicio de ambas sesiones: OK")

    # 2. Acceder al calendario desde Inicio
    click(
        corredor,
        'a.card-action[href="/calendario/"]'
    )

    WebDriverWait(corredor, 15).until(
        EC.url_contains("/calendario/")
    )

    verificar_grupo()

    print("Acceso al calendario desde Inicio: OK")
    print("Correspondencia con grupo asignado: OK")

    # 3. Consultar enero y navegar entre meses
    abrir_mes_corredor(MES)

    verificar_mes_vacio(corredor)

    navegar_mes(1, "2027-02")

    verificar_mes_vacio(corredor)

    navegar_mes(0, "2027-01")

    print("Consulta mensual: OK")
    print("Navegación entre meses: OK")

    # 4. Comprobar día inicialmente vacío
    seleccionar_dia(FECHA_ENTRENO)

    assert not celda(
        corredor, FECHA_ENTRENO
    ).find_elements(
        By.CSS_SELECTOR, ".cal-item"
    )

    assert visible(
        corredor,
        ".cal-detail .detail-desc"
    ).text.strip() == "Descanso"

    evidencia(corredor, "ANTES_GUARDADO")

    print("Verificación de fecha inicialmente vacía: OK")

    # 5. Preparar entrenamiento desde Profesor
    click(
        profesor,
        'a.btn-admin[href="/administracion/"]'
    )

    click(
        profesor,
        'a.admin-card[href="/gestion/calendarios/"]'
    )

    opciones = Select(
        visible(profesor, 'select[name="grupo"]')
    )

    coincidencias = [
        opcion for opcion in opciones.options
        if opcion.text.strip() == GRUPO
        or opcion.text.strip().startswith(GRUPO + " (")
    ]

    assert len(coincidencias) == 1

    grupo_id = coincidencias[0].get_attribute(
        "value"
    )

    assert grupo_id

    abrir_mes_profesor()
    verificar_mes_vacio(profesor)

    guardar_entrenamiento(
        TITULO,
        DESCRIPCION
    )

    evidencia(profesor, "PROFESOR_GUARDADO")

    print("Preparación del entrenamiento: OK")

    # 6. Consultar el entrenamiento guardado
    corredor.refresh()

    verificar_entrenamiento(
        TITULO,
        DESCRIPCION
    )

    evidencia(corredor, "CONSULTA_ENTRENAMIENTO")

    print("Disponibilidad sin publicación adicional: OK")
    print("Visualización del entrenamiento diario: OK")

    # 7. Modificar el entrenamiento
    guardar_entrenamiento(
        TITULO_EDITADO,
        DESCRIPCION_EDITADA
    )

    corredor.refresh()

    verificar_entrenamiento(
        TITULO_EDITADO,
        DESCRIPCION_EDITADA
    )

    evidencia(corredor, "ENTRENAMIENTO_ACTUALIZADO")

    print("Actualización de planificación: OK")

    # 8. Verificar persistencia
    corredor.refresh()

    verificar_entrenamiento(
        TITULO_EDITADO,
        DESCRIPCION_EDITADA
    )

    print("Persistencia de información: OK")

    # 9. Comprobar navegación con día seleccionado
    navegar_mes(1, "2027-02")

    fecha_arrastrada = parametros(
        corredor
    ).get("date", [""])[0]

    if (
        fecha_arrastrada
        and not fecha_arrastrada.startswith("2027-02")
    ):
        mensaje = (
            "La navegación conserva una fecha "
            "que pertenece al mes anterior."
        )

        observaciones.append(mensaje)

        evidencia(
            corredor,
            "OBSERVACION_NAVEGACION"
        )

        print("OBSERVACIÓN:", mensaje)

    else:
        print(
            "Navegación con fecha seleccionada: OK"
        )

    # 10. Consultar un día sin entrenamiento
    abrir_mes_corredor(MES)

    seleccionar_dia(FECHA_DESCANSO)

    assert not celda(
        corredor, FECHA_DESCANSO
    ).find_elements(
        By.CSS_SELECTOR, ".cal-item"
    )

    assert visible(
        corredor,
        ".cal-detail .detail-desc"
    ).text.strip() == "Descanso"

    evidencia(corredor, "DIA_DESCANSO")

    print("Visualización de día sin entrenamiento: OK")

    # 11. Limpiar exclusivamente datos de QA
    limpiar_datos_qa()

    abrir_mes_corredor(MES)
    verificar_mes_vacio(corredor)

    print("Limpieza de datos de prueba: OK")

    # 12. Regresar a Inicio
    click(
        corredor,
        '.cal-page-topbar a.page-back[href="/"]'
    )

    WebDriverWait(corredor, 15).until(
        EC.url_to_be(BASE_URL + "/")
    )

    print("Regreso a Inicio: OK")

    if observaciones:
        print("\nCP-09: APROBADO CON OBSERVACIONES")

        for observacion in observaciones:
            print("-", observacion)

    else:
        print("\nCP-09: APROBADO")

except Exception as error:
    for nombre, navegador in [
        ("PROFESOR", profesor),
        ("CORREDOR", corredor)
    ]:
        if navegador is not None:
            try:
                if EC.alert_is_present()(navegador):
                    navegador.switch_to.alert.dismiss()

                evidencia(
                    navegador,
                    f"FALLIDO_{nombre}"
                )

                print(
                    f"URL {nombre}:",
                    navegador.current_url
                )

            except Exception:
                pass

    print(f"\nError: {error}")
    print("CP-09: FALLIDO")
    print("Identificador de prueba:", fecha)
    print("Revisar Grupo QA Temporal, enero 2027.")
    print("No se realizará limpieza automática tras el error.")

    raise

finally:
    if profesor is not None:
        profesor.quit()

    if corredor is not None:
        corredor.quit()
