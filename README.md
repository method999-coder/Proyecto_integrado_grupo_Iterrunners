
# Iterrunners

![Python](https://img.shields.io/badge/Python-3.13+-blue?logo=python)
![Django](https://img.shields.io/badge/Django-6.0-green?logo=django)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-blue?logo=postgresql)
![License](https://img.shields.io/badge/License-Academic-orange)

**Iterrunners** es una plataforma web integral diseñada para la gestión y optimización del entrenamiento en clubes de running. Desarrollada bajo metodologías ágiles (Scrum), la aplicación conecta a corredores, profesores y administradores en un ecosistema unificado que automatiza el seguimiento del rendimiento mediante la integración con la API de Strava.

---

## Características y Módulos Funcionales

El sistema está dividido en módulos específicos según el rol del usuario (Corredor, Profesor, Administrador):

### 1. Módulo del Corredor

- **Dashboard Personalizado:** Visualización del entrenamiento del día, zonas de ritmo (Runners/Trail) y resumen semanal de kilómetros.
- **Calendario de Entrenamientos:** Navegación interactiva por meses para visualizar la carga de trabajo planificada por el staff.
- **Registro de Cumplimiento:** Marcado manual de entrenamientos realizados con opción a agregar comentarios.
- **Módulo de Estadísticas:** Análisis de rendimiento (volumen, tiempo, elevación, ritmo) basado en datos históricos.
- **Historial de Carreras Manuales:** Registro y seguimiento de marcas personales en distancias clave (3K, 5K, 10K, 21K, 42K).
- **Integración Strava:**
  - Autenticación OAuth 2.0 segura.
  - Sincronización automática de actividades.
  - *Auto-cumplimiento:* El sistema marca automáticamente los entrenamientos como realizados si detecta una actividad Strava compatible en la fecha.

### 2. Módulo del Staff (Profesores y Administradores)

- **Gestión de Corredores (CRUD):** Creación, edición y eliminación de perfiles de corredores. Generación de contraseñas temporales con obligación de cambio en el primer login.
- **Administración de Grupos:** Creación y asignación de grupos de entrenamiento, con scoped queries (filtrado automático por club).
- **Gestión de Calendarios:**
  - Asignación de entrenamientos diarios con recursos adjuntos.
  - Herramienta de "Copiar Mes" para replicar planificaciones de meses anteriores.
- **Control de Ritmos:** Ingreso y edición de zonas de ritmo (REG, R1, R2, etc.) adaptadas a la modalidad del corredor.
- **Panel de Cumplimiento:**
  - Vista "Cumplimiento Hoy": Monitoreo en tiempo real del estado de los grupos.
  - Vista "Cumplidos": Detalle de corredores que completaron el entreno, incluyendo métricas extraídas de Strava (km, tiempo, ritmo).
- **Actividad de Usuarios:** Dashboard administrativo para auditar el último acceso de los usuarios y su estado de conexión con Strava.

---

## Arquitectura

Iterrunners utiliza una arquitectura cliente-servidor en N capas, organizada en tres capas principales:

| Capa | Responsabilidad | Archivos principales |
|---|---|---|
| Presentación | Interfaz para Administradores, Profesores y Corredores. Diseño responsivo y soporte PWA. | `users/templates/users/`, `users/static/`, `manifest.webmanifest`, `service-worker.js` |
| Aplicación y lógica de negocio | Procesa las solicitudes, gestiona la autenticación, verifica permisos por rol y club, procesa formularios y se comunica con Strava, Brevo y Nominatim. | `users/views.py`, `users/forms.py`, `users/urls.py`, `users/email_backend.py` |
| Datos | Base de datos PostgreSQL alojada en Supabase. Django se comunica con esta capa mediante su ORM. | `users/models.py`, `users/migrations/` |

---

## Stack Tecnológico

- **Backend:** Python 3.13 (3.14 en Render), Django 6.0
- **Base de Datos:** PostgreSQL en Supabase (SQLite en memoria solo para las pruebas automatizadas)
- **Frontend:** HTML5, CSS3, JavaScript, Django Templates (diseño responsivo y PWA)
- **APIs Externas:** Strava API v3 (OAuth 2.0) y Brevo (correo de recuperación de contraseña)
- **Geolocalización:** Nominatim (OpenStreetMap) para geocodificación inversa.
- **Control de Versiones:** Git & GitHub (flujo de trabajo con Pull Requests y Code Review).
- **Despliegue:** Render (Gunicorn + WhiteNoise)

---

## Obtención del proyecto

### Desde GitHub

```bash
git clone https://github.com/method999-coder/Proyecto_integrado_grupo_Iterrunners.git
cd Proyecto_integrado_grupo_Iterrunners
```

También se puede descargar el proyecto mediante la opción **Code → Download ZIP** del repositorio.

### Desde el archivo ZIP de entrega académica

En caso de recibir directamente el archivo ZIP del proyecto, descomprimirlo y acceder a la carpeta que contiene `manage.py`, `requirements.txt` e `install.bat`.

No es necesario clonar el repositorio ni utilizar Git. El entorno virtual y las dependencias se generan durante la instalación.

---

## Configuración

La configuración de la base de datos y de las variables de entorno se encuentra documentada en los siguientes apartados del informe del proyecto:

- **6.1.3:** Configuración de la base de datos.
- **6.1.4:** Configuración de variables de entorno.

Para la instalación y evaluación del sistema, se debe crear un proyecto independiente en Supabase y configurar el archivo `.env` antes de continuar.

Strava y Brevo son opcionales y pueden mantenerse desactivados.

El archivo `.env` está en `.gitignore` y **nunca** debe subirse al repositorio.

---

## Instalación local

### 1. Instalación automática (Windows)

Con Python 3.13 o superior instalado y el archivo `.env` configurado, abrir PowerShell desde la carpeta raíz del proyecto y ejecutar:

```powershell
.\install.bat
```

El instalador automatiza la creación del entorno virtual, la instalación de dependencias, la recopilación de archivos estáticos, la ejecución de pruebas automatizadas y la verificación de la conexión con PostgreSQL.

Durante la instalación, seleccionar `S` (Sí) cuando se solicite aplicar las migraciones, crear un superusuario e iniciar el servidor de desarrollo.

Los grupos **Admin**, **Profesor** y **Corredor** se crean automáticamente.

### 2. Instalación manual (Windows, macOS y Linux)

```bash
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# macOS / Linux:        source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt

# Verificar la instalación (usa SQLite en memoria, no necesita Supabase)
python manage.py check --settings=iterrunners.settings_test
```

Resultado esperado: `System check identified no issues (0 silenced).`

---

## Ejecución

### Instalación automática

Si se utilizó `install.bat`, no es necesario repetir la instalación para iniciar nuevamente el sistema.

```powershell
.\venv\Scripts\Activate.ps1
python manage.py runserver
```

### Instalación manual

```bash
python manage.py migrate            # solo sobre la base independiente, nunca sobre producción
python manage.py createsuperuser    # cuenta de Administrador
python manage.py runserver          # http://127.0.0.1:8000/
```

- En una base nueva, si se realizó la instalación manual, crear en `/admin/` → Grupos los grupos **Admin**, **Profesor** y **Corredor**, y asignar cada usuario a su grupo.
- Para probar Strava, usar `python manage.py runserver localhost:8766` y entrar siempre por `localhost`.

| Ruta | Descripción |
|---|---|
| `/accounts/login/` | Inicio de sesión |
| `/` | Página principal según el rol |
| `/administracion/` | Panel interno para profesores y administradores |
| `/admin/` | Panel de administración de Django |
| `/_health/` | Verificación de estado del servicio |

---

## Pruebas

```bash
python manage.py test --settings=iterrunners.settings_test
python manage.py makemigrations --check --dry-run --settings=iterrunners.settings_test
```

- La suite contiene 35 pruebas automatizadas de Django que usan SQLite en memoria y no necesitan Supabase.
- El segundo comando debe responder `No changes detected`.
- Las pruebas de Selenium están en `qa/` y se ejecutan por separado.

---

## Despliegue (Render)

| Campo | Valor |
|---|---|
| Build Command | `bash render-build.sh && python manage.py migrate` |
| Start Command | `gunicorn iterrunners.wsgi:application` |
| Health Check Path | `/_health/` |
| Rama | `main` |

- `render-build.sh` instala las dependencias y recopila los archivos estáticos; las migraciones se agregan en el Build Command.
- Las variables de entorno de producción se cargan en Render según `.env.production.example` (`DEBUG=False`, `SECRET_KEY` propia, dominio en `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS`).
- Antes de un despliegue importante: `python manage.py check --deploy`.
