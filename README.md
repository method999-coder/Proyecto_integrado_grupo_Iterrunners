# Iterrunners

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python)
![Django](https://img.shields.io/badge/Django-5.x-green?logo=django)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-blue?logo=postgresql)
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

## Stack Tecnológico

- **Backend:** Python 3.13, Django 5.x
- **Base de Datos:** PostgreSQL (Local para desarrollo, Supabase para producción)
- **Frontend:** HTML5, CSS3, JavaScript, Django Templates (Diseño Responsivo)
- **APIs Externas:** Strava API v3 (OAuth 2.0, Webhooks)
- **Geolocalización:** Nominatim (OpenStreetMap) para geocodificación inversa.
- **Control de Versiones:** Git & GitHub (Flujo de trabajo con Pull Requests y Code Review).
- **Despliegue:** Render

---
