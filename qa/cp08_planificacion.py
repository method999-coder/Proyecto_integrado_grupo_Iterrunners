
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from getpass import getpass
from pathlib import Path
from datetime import datetime
from urllib.parse import urlencode, urlparse, parse_qs

BASE_URL = "http://127.0.0.1:8766"
URL_CALENDARIO = BASE_URL + "/gestion/calendarios/"

GRUPO = "Grupo QA Temporal"
ANIO = 2027
MES_ORIGEN = 1
MES_DESTINO = 2

fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

titulo_original = f"CP08-{fecha} Rodaje"
titulo_editado = f"CP08-{fecha} Rodaje editado"
titulo_fuerza = f"CP08-{fecha} Fuerza"

carpeta = Path.home() / "QA_Evidencias"
carpeta.mkdir(exist_ok=True)

usuario = input("Usuario Profesor: ")
password = getpass("Contraseña: ")

driver = webdriver.Chrome()
driver.maximize_window()
wait = WebDriverWait(driver, 15)


def evidencia(etapa):
    driver.save_screenshot(
        str(carpeta / f"CP08_{etapa}_{fecha}.png")
    )


def visible(selector):
    return wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, selector)
        )
    )


def click(selector):
    wait.until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, selector)
        )
    ).click()


def campo(selector, valor):
    elemento = visible(selector)
    elemento.clear()
    elemento.send_keys(valor)


def seleccionar(selector, valor):
    Select(visible(selector)).select_by_value(str(valor))


def abrir_mes(mes, dia=None):
    parametros = {
        "grupo": grupo_id,
        "month": mes,
        "year": ANIO
    }

    if dia:
        parametros["date"] = f"{ANIO}-{mes:02d}-{dia:02d}"

    driver.get(
        URL_CALENDARIO + "?" + urlencode(parametros)
    )

    assert GRUPO in visible(".cal-title .cal-sub").text

    wait.until(
        EC.presence_of_element_located(
            (By.CSS_SELECTOR, "a.cal-cell")
        )
    )


def verificar_mes(mes):
    parametros = parse_qs(
        urlparse(driver.current_url).query
    )

    assert urlparse(driver.current_url).path == (
        "/gestion/calendarios/"
    )
    assert parametros.get("grupo") == [grupo_id]
    assert parametros.get("month") == [str(mes)]
    assert parametros.get("year") == [str(ANIO)]


def entrenamientos_visibles():
    registros = {}

    celdas = driver.find_elements(
        By.CSS_SELECTOR, "a.cal-cell"
    )

    for celda in celdas:
        items = celda.find_elements(
            By.CSS_SELECTOR, ".cal-item"
        )

        if items:
            parametros = parse_qs(
                urlparse(
                    celda.get_attribute("href")
                ).query
            )

            dia = parametros["date"][0]

            titulos = celda.find_elements(
                By.CSS_SELECTOR, ".cal-item-title"
            )

            assert len(items) == 1
            assert len(titulos) == 1

            registros[dia] = titulos[0].text.strip()

    return registros


def comprobar_registros(esperados):
    obtenidos = entrenamientos_visibles()

    assert obtenidos == esperados, (
        f"Registros esperados: {esperados}\n"
        f"Registros obtenidos: {obtenidos}"
    )


def verificar_detalle(titulo, descripcion):
    assert visible(
        ".cal-detail .detail-name"
    ).text.strip() == titulo

    assert descripcion in visible(
        ".cal-detail .detail-desc"
    ).text


def guardar_entrenamiento(
    mes, dia, modalidad, tipo, titulo, descripcion
):
    abrir_mes(mes)

    fecha_dia = f"{ANIO}-{mes:02d}-{dia:02d}"

    click(
        f'a.cal-cell[href$="&date={fecha_dia}"]'
    )

    click("a.cal-edit-btn")

    seleccionar("#id_modalidad", modalidad)
    seleccionar("#id_tipo", tipo)

    campo("#id_titulo", titulo)
    campo("#id_descripcion", descripcion)

    click(
        'form.form-card[method="post"] '
        '.form-actions button[type="submit"]'
    )

    wait.until(
        EC.url_contains("/gestion/calendarios/?")
    )

    verificar_mes(mes)

    verificar_detalle(titulo, descripcion)

    driver.refresh()

    verificar_detalle(titulo, descripcion)


def copiar_mes():
    abrir_mes(MES_DESTINO)

    click(
        'a.btn-action[href^="/gestion/calendarios/copiar-mes/"]'
    )

    seleccionar("#grupo_origen", grupo_id)

    wait.until(
        lambda d: d.find_element(
            By.ID, "mes_origen"
        ).is_enabled()
    )

    Select(
        visible("#mes_origen")
    ).select_by_visible_text(
        f"Enero {ANIO} ({GRUPO})"
    )

    assert driver.find_element(
        By.ID, "anio_origen"
    ).get_attribute("value") == str(ANIO)

    click(
        'form.app-form .form-actions button[type="submit"]'
    )

    wait.until(
        EC.url_contains("/gestion/calendarios/?")
    )

    verificar_mes(MES_DESTINO)


def borrar_mes(mes, esperados, confirmar):
    abrir_mes(mes)

    verificar_mes(mes)

    # Control de seguridad antes de eliminar
    comprobar_registros(esperados)

    formulario = visible(
        'form[action="/gestion/calendarios/borrar-mes/"]'
    )

    assert formulario.find_element(
        By.NAME, "grupo"
    ).get_attribute("value") == grupo_id

    assert formulario.find_element(
        By.NAME, "month"
    ).get_attribute("value") == str(mes)

    assert formulario.find_element(
        By.NAME, "year"
    ).get_attribute("value") == str(ANIO)

    click(
        'form[action="/gestion/calendarios/borrar-mes/"] '
        'button[type="submit"]'
    )

    alerta = wait.until(EC.alert_is_present())

    mensaje = alerta.text

    print("Confirmación:", mensaje)

    nombre_mes = {
        1: "enero",
        2: "febrero"
    }[mes]

    if (
        GRUPO not in mensaje
        or nombre_mes not in mensaje.lower()
    ):
        alerta.dismiss()
        raise AssertionError(
            "Confirmación de borrado no identificada"
        )

    if confirmar:
        alerta.accept()

        mensaje_exito = visible(
            ".messages-wrap .msg-success"
        ).text

        assert "Se borraron" in mensaje_exito

        print(mensaje_exito)

        evidencia(f"BORRADO_MES_{mes}")

        abrir_mes(mes)
        comprobar_registros({})

    else:
        alerta.dismiss()

        driver.refresh()

        comprobar_registros(esperados)


try:
    # 1. Inicio de sesión
    driver.get(
        BASE_URL + "/accounts/login/?next=/"
    )

    campo("#id_username", usuario)
    campo("#id_password", password)

    click('form.auth-form button[type="submit"]')

    wait.until(EC.url_to_be(BASE_URL + "/"))

    print("Inicio de sesión: OK")

    # 2. Acceso al módulo de planificación
    click('a.btn-admin[href="/administracion/"]')

    click(
        'a.admin-card[href="/gestion/calendarios/"]'
    )

    print("Acceso al módulo de planificación: OK")

    # 3. Seleccionar grupo, mes y año
    opciones = Select(
        visible('select[name="grupo"]')
    )

    opciones.select_by_visible_text(GRUPO)

    grupo_id = opciones.first_selected_option.get_attribute(
        "value"
    )

    assert grupo_id

    seleccionar('select[name="month"]', MES_ORIGEN)
    seleccionar('select[name="year"]', ANIO)

    click('form.form-compact button[type="submit"]')

    wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, ".cal-title .cal-sub")
        )
    )

    verificar_mes(MES_ORIGEN)

    print("Selección de grupo, mes y año: OK")

    # 4. Comprobar que ambos meses estén vacíos
    abrir_mes(MES_ORIGEN)
    comprobar_registros({})

    abrir_mes(MES_DESTINO)
    comprobar_registros({})

    evidencia("LINEA_BASE")

    print("Verificación de meses vacíos: OK")

    # 5. Crear dos entrenamientos diarios
    guardar_entrenamiento(
        MES_ORIGEN,
        15,
        "runners",
        "entreno",
        titulo_original,
        "30 min suaves"
    )

    evidencia("CREACION_RODAJE")

    guardar_entrenamiento(
        MES_ORIGEN,
        31,
        "trail",
        "core",
        titulo_fuerza,
        "Trabajo de fuerza general"
    )

    registros_enero = {
        f"{ANIO}-01-15": titulo_original,
        f"{ANIO}-01-31": titulo_fuerza
    }

    abrir_mes(MES_ORIGEN)
    comprobar_registros(registros_enero)

    evidencia("PLAN_MENSUAL")

    print("Creación de entrenamientos diarios: OK")

    driver.refresh()

    comprobar_registros(registros_enero)

    print("Consulta y persistencia: OK")

    # 6. Editar entrenamiento existente
    guardar_entrenamiento(
        MES_ORIGEN,
        15,
        "runners",
        "entreno",
        titulo_editado,
        "35 min suaves"
    )

    registros_enero[
        f"{ANIO}-01-15"
    ] = titulo_editado

    evidencia("EDICION")

    abrir_mes(MES_ORIGEN)
    comprobar_registros(registros_enero)

    print("Edición y persistencia: OK")

    # 7. Copiar planificación a febrero
    copiar_mes()

    mensaje = visible(
        ".messages-wrap .msg-success"
    ).text

    assert "Se copiaron" in mensaje

    registros_febrero = {
        f"{ANIO}-02-15": titulo_editado
    }

    comprobar_registros(registros_febrero)

    evidencia("COPIA_MENSUAL")

    print("Copia mensual: OK")
    print("Omisión de fecha inexistente en febrero: OK")

    # 8. Repetir copia y verificar registros visibles
    copiar_mes()

    mensaje = visible(
        ".messages-wrap .msg-warning"
    ).text

    assert "No se copiaron" in mensaje

    comprobar_registros(registros_febrero)

    evidencia("COPIA_REPETIDA")

    print("Control de copia repetida: OK")

    # 9. Cancelar eliminación mensual
    borrar_mes(
        MES_ORIGEN,
        registros_enero,
        confirmar=False
    )

    evidencia("CANCELACION")

    print("Cancelación de borrado mensual: OK")

    # 10. Eliminar exclusivamente los datos de QA
    borrar_mes(
        MES_DESTINO,
        registros_febrero,
        confirmar=True
    )

    borrar_mes(
        MES_ORIGEN,
        registros_enero,
        confirmar=True
    )

    print("Eliminación de planificaciones de prueba: OK")

    # 11. Verificar eliminación y persistencia
    abrir_mes(MES_ORIGEN)
    comprobar_registros({})

    evidencia("ENERO_VACIO")

    abrir_mes(MES_DESTINO)
    comprobar_registros({})

    evidencia("FEBRERO_VACIO")

    print("Verificación posterior a la eliminación: OK")

    print("\nCP-08: APROBADO")

except Exception as error:
    try:
        if EC.alert_is_present()(driver):
            driver.switch_to.alert.dismiss()

        evidencia("FALLIDO")

        print("URL actual:", driver.current_url)

    except Exception:
        pass

    print(f"\nError: {error}")
    print("CP-08: FALLIDO")
    print(f"Identificador de prueba: CP08-{fecha}")
    print("Revisar los meses de enero y febrero de 2027.")
    print("No se realizará una limpieza automática tras el error.")

    raise

finally:
    driver.quit()
