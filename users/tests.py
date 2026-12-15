from datetime import date, datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import requests

from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.models import Group, User
# INICIO - Probar ambos estados de Strava con configuración explícita
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
# FIN - Probar ambos estados de Strava con configuración explícita
from django.templatetags.static import static
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.utils import timezone

from .forms import RitmoForm
from .models import CumplimientoEntrenamiento, EntrenamientoDiario, Grupo, Perfil, Ritmo, StravaActividad, Club


class RitmoFormTests(SimpleTestCase):
	def test_acepta_zonas_vacias_y_notaciones_de_ritmo_existentes(self):
		datos_test = {"fecha": "2026-12-03", "distancia_test_m": "3000"}
		for ritmos in ({}, {"reg_min": "06:30", "paso_vo2max": "4:30"}, {"reg_min": "145", "reg_max": "160"}):
			with self.subTest(ritmos=ritmos):
				form = RitmoForm({**datos_test, **ritmos})
				self.assertTrue(form.is_valid(), form.errors)

	def test_rechaza_letras_y_signos_negativos_en_campos_de_ritmo(self):
		for campo, valor in (
			("reg_min", "abc"), ("reg_max", "145ppm"), ("r1_min", "06:ñ0"),
			("r2_max", "-04:30"), ("ca_min", "−145"), ("can_max", "－145"),
			("paso_vo2max", "4m30"),
		):
			with self.subTest(campo=campo, valor=valor):
				form = RitmoForm({"fecha": "2026-12-03", "distancia_test_m": "3000", campo: valor})
				self.assertFalse(form.is_valid())
				self.assertEqual(form.errors.as_data()[campo][0].code, "caracteres_ritmo")


class CriticalViewsTests(TestCase):
	def assert_basic_csp(self, response):
		directivas = [parte.strip() for parte in response["Content-Security-Policy"].split(";") if parte.strip()]
		self.assertCountEqual(directivas, ["object-src 'none'", "base-uri 'none'", "frame-ancestors 'none'"])
		self.assertNotIn("Content-Security-Policy-Report-Only", response.headers)

	def assert_private_no_store(self, response):
		directives = {directive.strip() for directive in response.get("Cache-Control", "").split(",")}
		self.assertTrue({"no-store", "private"}.issubset(directives), directives)
		self.assertNotIn("public", directives)

	@override_settings(
		EMAIL_BACKEND="users.email_backend.BrevoEmailBackend",
		BREVO_API_KEY="fake-brevo-key",
		DEFAULT_FROM_EMAIL="Iter Runners <academico@example.com>",
	)
	def test_password_reset_sends_django_link_via_brevo(self):
		User.objects.create_user("runner_email", email="runner@example.com", password="testpass123")
		reset_url = reverse("password_reset")

		with patch("users.email_backend.requests.post") as post:
			post.return_value.status_code = 201
			response = self.client.post(reset_url, {"email": "runner@example.com"})
			self.assertRedirects(response, reverse("password_reset_done"))
			self.assertRedirects(
				self.client.post(reset_url, {"email": "unknown@example.com"}),
				reverse("password_reset_done"),
			)
			post.assert_called_once()

		request = post.call_args
		self.assertEqual(request.args, ("https://api.brevo.com/v3/smtp/email",))
		self.assertEqual(request.kwargs["headers"]["api-key"], "fake-brevo-key")
		self.assertFalse(request.kwargs["allow_redirects"])
		payload = request.kwargs["json"]
		self.assertEqual(payload["sender"], {"name": "Iter Runners", "email": "academico@example.com"})
		self.assertEqual(payload["to"], [{"email": "runner@example.com"}])
		reset_link = next(line.strip() for line in payload["textContent"].splitlines() if line.startswith("http"))
		reset_page = self.client.get(urlsplit(reset_link).path, follow=True)
		self.assertTemplateUsed(reset_page, "users/password_reset_confirm.html")
		self.assertTrue(reset_page.context["validlink"])
		self.assert_private_no_store(reset_page)

	@override_settings(
		EMAIL_BACKEND="users.email_backend.BrevoEmailBackend",
		BREVO_API_KEY="fake-brevo-key",
		DEFAULT_FROM_EMAIL="academico@example.com",
	)
	def test_password_reset_keeps_generic_response_on_brevo_error(self):
		User.objects.create_user("runner_mail_error", email="runner@example.com", password="testpass123")
		with patch("users.email_backend.requests.post") as post:
			post.return_value.status_code = 503
			with self.assertLogs("django.contrib.auth", level="ERROR") as logs:
				response = self.client.post(reverse("password_reset"), {"email": "runner@example.com"})

		self.assertRedirects(response, reverse("password_reset_done"))
		self.assertIn("HTTP 503", logs.output[0])
		self.assertNotIn("fake-brevo-key", logs.output[0])
		self.assertNotIn("runner@example.com", logs.output[0])

	def _create_user_with_profile(self, username, role, django_group_name, grupo=None, is_superuser=False):
		user = User.objects.create_user(username=username, password="testpass123")
		user.is_superuser = is_superuser
		user.is_staff = is_superuser
		user.save()

		if django_group_name:
			group, _ = Group.objects.get_or_create(name=django_group_name)
			user.groups.add(group)

		perfil, _ = Perfil.objects.get_or_create(usuario=user)
		perfil.nombre = username
		perfil.rol = role
		perfil.grupo = grupo
		perfil.club = grupo.club if grupo and grupo.club else None
		perfil.must_change_password = False
		perfil.save()
		return user, perfil

	def _create_club_and_group(self, club_name, group_name):
		club = Club.objects.create(nombre=club_name)
		grupo = Grupo.objects.create(nombre=group_name, club=club)
		return club, grupo

	def test_csp_basica_se_aplica_a_respuestas_publicas_y_de_autenticacion(self):
		for ruta in ("login", "password_reset", "privacy_policy", "service_worker"):
			with self.subTest(ruta=ruta):
				respuesta = self.client.get(reverse(ruta))
				self.assertEqual(respuesta.status_code, 200)
				self.assert_basic_csp(respuesta)

	def test_paginas_privadas_de_los_tres_roles_usan_no_store(self):
		_, grupo = self._create_club_and_group("Club Caché", "Grupo Caché")
		for rol, nombre_grupo, rutas in (
			("corredor", "Corredor", ("home", "perfil", "calendario", "estadisticas")),
			("profesor", "Profesor", ("gestion_corredores", "gestion_calendarios", "cumplimiento_hoy")),
			("admin", "Admin", ("administracion", "actividad_usuarios", "gestion_grupos")),
		):
			usuario, _ = self._create_user_with_profile(f"cache-{rol}", rol, nombre_grupo, grupo)
			self.client.force_login(usuario)
			for ruta in rutas:
				with self.subTest(rol=rol, ruta=ruta):
					respuesta = self.client.get(reverse(ruta))
					self.assertEqual(respuesta.status_code, 200)
					self.assert_private_no_store(respuesta)
					self.assert_basic_csp(respuesta)

	def test_autenticacion_recuperacion_y_cierre_protegen_si_no_hay_sesion(self):
		for ruta, argumentos, estado in (
			("login", [], 200),
			("password_reset", [], 200),
			("password_reset_done", [], 200),
			("password_reset_confirm", ["MQ", "invalid-token"], 200),
			("password_reset_complete", [], 200),
			("cambiar_password", [], 302),
			("strava_callback", [], 302),
			("admin:login", [], 200),
		):
			with self.subTest(ruta=ruta):
				respuesta = self.client.get(reverse(ruta, args=argumentos))
				self.assertEqual(respuesta.status_code, estado)
				self.assert_private_no_store(respuesta)

		usuario, _ = self._create_user_with_profile("cache-logout", "corredor", "Corredor")
		self.client.force_login(usuario)
		respuesta = self.client.post(reverse("logout"))
		self.assertRedirects(respuesta, reverse("login"))
		self.assertNotIn("_auth_user_id", self.client.session)
		self.assert_private_no_store(respuesta)

	@override_settings(DEBUG=False, WHITENOISE_USE_FINDERS=True, WHITENOISE_AUTOREFRESH=True)
	def test_recursos_publicos_conservan_sus_cabeceras_de_cache(self):
		privacidad = self.client.get(reverse("privacy_policy"))
		self.assertEqual(privacidad.status_code, 200)
		self.assertNotIn("no-store", privacidad.get("Cache-Control", ""))

		admin, _ = self._create_user_with_profile("cache-admin", "admin", "Admin", is_superuser=True)
		self.client.force_login(admin)
		respuesta = self.client.get(reverse("admin:index"))
		self.assertEqual(respuesta.status_code, 200)
		self.assert_private_no_store(respuesta)
		self.assert_basic_csp(respuesta)

		for recurso in ("css/style.css", "imagen/icono-192.png", "manifest.webmanifest"):
			with self.subTest(recurso=recurso):
				respuesta = self.client.get(static(recurso))
				self.assertEqual(respuesta.status_code, 200)
				self.assertIn("public", respuesta["Cache-Control"])
				self.assertNotIn("no-store", respuesta["Cache-Control"])
				self.assertNotIn("Content-Security-Policy", respuesta.headers)

		worker = self.client.get(reverse("service_worker"))
		self.assertContains(worker, "self.addEventListener")
		self.assertEqual(worker["Content-Type"], "application/javascript")
		for respuesta in (worker, self.client.get(reverse("healthcheck")), self.client.get(reverse("admin:jsi18n"))):
			self.assertEqual(respuesta.status_code, 200)
			self.assertNotIn("no-store", respuesta.get("Cache-Control", ""))

	def test_crear_grupo_rechaza_duplicados_y_conserva_el_formulario(self):
		club, grupo = self._create_club_and_group("Club Grupos", "Fondo Largo")
		profesor, _ = self._create_user_with_profile("profesor-grupos", "profesor", "Profesor", grupo)
		self.client.force_login(profesor)
		url = reverse("crear_grupo")
		for nombre in ("Fondo Largo", "fondo largo", "  FONDO   LARGO  "):
			with self.subTest(nombre=nombre):
				datos = {"nombre": nombre, "descripcion": "Descripción ingresada"}
				respuesta = self.client.post(url, datos)
				form = respuesta.context["form"]
				self.assertFormError(form, "nombre", "Ya existe un grupo con este nombre en el club")
				self.assertEqual(form["nombre"].value(), nombre)
				self.assertEqual(form["descripcion"].value(), datos["descripcion"])
				self.assertContains(respuesta, "Ya existe un grupo con este nombre en el club")
				self.assertEqual(Grupo.objects.filter(club=club).count(), 1)

	def test_crear_grupo_acepta_el_mismo_nombre_en_otro_club(self):
		self._create_club_and_group("Club Origen", "Fondo Largo")
		club, grupo = self._create_club_and_group("Club Destino", "Grupo Base")
		profesor, _ = self._create_user_with_profile("profesor-destino", "profesor", "Profesor", grupo)
		self.client.force_login(profesor)
		respuesta = self.client.post(reverse("crear_grupo"), {"nombre": "Fondo Largo"})
		self.assertRedirects(respuesta, reverse("gestion_grupos"))
		self.assertTrue(Grupo.objects.filter(club=club, nombre="Fondo Largo").exists())

	def test_editar_grupo_conserva_nombre_propio_y_rechaza_duplicar_otro(self):
		club, grupo = self._create_club_and_group("Club Edición", "Grupo Base")
		Grupo.objects.create(club=club, nombre="Fondo  Largo")
		profesor, _ = self._create_user_with_profile("profesor-editar-grupo", "profesor", "Profesor", grupo)
		_, corredor = self._create_user_with_profile("corredor-del-grupo", "corredor", "Corredor", grupo)
		entrenamiento = EntrenamientoDiario.objects.create(grupo=grupo, fecha=date(2026, 12, 11))
		self.client.force_login(profesor)
		url = reverse("editar_grupo", args=[grupo.pk])

		respuesta = self.client.post(url, {"nombre": "fondo largo", "descripcion": "Cambio rechazado"})
		self.assertFormError(respuesta.context["form"], "nombre", "Ya existe un grupo con este nombre en el club")
		grupo.refresh_from_db()
		self.assertEqual((grupo.nombre, grupo.descripcion), ("Grupo Base", ""))

		for nombre in ("Grupo Base", "Grupo Nuevo"):
			with self.subTest(nombre=nombre):
				respuesta = self.client.post(url, {"nombre": nombre, "descripcion": "Descripción actualizada"})
				self.assertRedirects(respuesta, reverse("gestion_grupos"))
				grupo.refresh_from_db()
				self.assertEqual((grupo.nombre, grupo.descripcion), (nombre, "Descripción actualizada"))
		corredor.refresh_from_db()
		entrenamiento.refresh_from_db()
		self.assertEqual(corredor.grupo_id, grupo.pk)
		self.assertEqual(entrenamiento.grupo_id, grupo.pk)

	def test_django_admin_valida_nombres_de_grupo_segun_el_club_elegido(self):
		club, grupo = self._create_club_and_group("Club Admin Uno", "Fondo Largo")
		otro_club, otro_grupo = self._create_club_and_group("Club Admin Dos", "Grupo Base")
		admin, _ = self._create_user_with_profile("admin-grupos", "admin", "Admin", otro_grupo, is_superuser=True)
		self.client.force_login(admin)
		crear = reverse("admin:users_grupo_add")
		editar = reverse("admin:users_grupo_change", args=[grupo.pk])
		listado = reverse("admin:users_grupo_changelist")
		datos = {"nombre": "  FONDO   LARGO  ", "descripcion": "Descripción de Admin", "club": club.pk}

		respuesta = self.client.post(crear, datos)
		form = respuesta.context["adminform"].form
		self.assertFormError(form, "nombre", "Ya existe un grupo con este nombre en el club")
		self.assertEqual(form["descripcion"].value(), datos["descripcion"])
		self.assertEqual(Grupo.objects.filter(club=club).count(), 1)

		self.assertRedirects(self.client.post(editar, {**datos, "nombre": grupo.nombre}), listado)
		self.assertRedirects(self.client.post(crear, {**datos, "club": otro_club.pk}), listado)
		respuesta = self.client.post(editar, {**datos, "club": otro_club.pk})
		self.assertFormError(respuesta.context["adminform"].form, "nombre", "Ya existe un grupo con este nombre en el club")
		grupo.refresh_from_db()
		self.assertEqual(grupo.club_id, club.pk)
		self.assertTrue(Grupo.objects.filter(club=otro_club, nombre="FONDO   LARGO").exists())

	def test_crear_ritmo_rechaza_post_invalido_y_conserva_valores(self):
		_, grupo = self._create_club_and_group("Club Ritmos", "Grupo Ritmos")
		profesor, _ = self._create_user_with_profile("profesor-ritmos", "profesor", "Profesor", grupo)
		corredor, perfil = self._create_user_with_profile("corredor-ritmos", "corredor", "Corredor", grupo)
		self.client.force_login(profesor)
		url = reverse("crear_ritmo", kwargs={"perfil_id": perfil.pk})
		for tipo, invalido, valido in (("runners", "abc", "05:30"), ("trail", "-145", "160")):
			with self.subTest(tipo=tipo):
				response = self.client.post(url, {
					"tipo": tipo, "fecha": "2026-12-03", "distancia_test_m": "3000",
					"reg_min": invalido, "reg_max": valido,
				})
				self.assertContains(response, "El ritmo no puede contener letras ni signos negativos.")
				self.assertContains(response, f'value="{invalido}"')
				self.assertContains(response, f'value="{valido}"')
				self.assertContains(response, 'pattern=')
				self.assertFalse(Ritmo.objects.filter(usuario=corredor, tipo=tipo).exists())

	def test_editar_ritmo_actual_valida_y_actualiza_el_perfil_sin_duplicar(self):
		_, grupo = self._create_club_and_group("Club Edición Runners", "Grupo Runners")
		profesor, _ = self._create_user_with_profile("profesor-edicion", "profesor", "Profesor", grupo)
		corredor, perfil = self._create_user_with_profile("corredor-edicion", "corredor", "Corredor", grupo)
		anterior = Ritmo.objects.create(usuario=corredor, fecha=date(2026, 11, 30), reg_min="07:15")
		actual = Ritmo.objects.create(usuario=corredor, fecha=date(2026, 12, 1), reg_min="06:15")
		self.client.force_login(profesor)
		url = reverse("editar_ritmo", args=[perfil.pk, actual.pk])
		url_anterior = reverse("editar_ritmo", args=[perfil.pk, anterior.pk])
		volver = reverse("crear_ritmo", args=[perfil.pk]) + "?tipo=runners"
		lista = self.client.get(volver)
		self.assertContains(lista, f'href="{url}">Editar</a>')
		self.assertContains(lista, f'href="{url_anterior}">Editar</a>')
		self.assertContains(lista, reverse("eliminar_ritmo", args=[perfil.pk, actual.pk]))
		formulario = self.client.get(url)
		self.assertContains(formulario, "Guardar cambios")
		self.assertContains(formulario, f'href="{volver}">Cancelar</a>')
		self.assertContains(formulario, 'value="2026-12-01"')
		self.assertContains(formulario, 'value="06:15"')
		self.client.get(volver)
		actual.refresh_from_db()
		self.assertEqual(actual.reg_min, "06:15")

		datos = {"fecha": "2026-12-01", "distancia_test_m": "3500", "reg_min": "-05:10"}
		rechazado = self.client.post(url, datos)
		self.assertContains(rechazado, "El ritmo no puede contener letras ni signos negativos.")
		self.assertContains(rechazado, 'value="-05:10"')
		actual.refresh_from_db()
		self.assertEqual(actual.reg_min, "06:15")

		datos["reg_min"] = "05:10"
		self.assertRedirects(self.client.post(url, datos), volver)
		actual.refresh_from_db()
		anterior.refresh_from_db()
		self.assertEqual((actual.distancia_test_m, actual.reg_min), (3500, "05:10"))
		self.assertEqual(anterior.reg_min, "07:15")
		self.assertEqual(corredor.ritmos.count(), 2)
		self.client.force_login(corredor)
		self.assertContains(self.client.get(reverse("perfil")), "05:10")

	def test_editar_control_trail_anterior_conserva_modalidad_y_campos_ocultos(self):
		_, grupo = self._create_club_and_group("Club Edición Trail", "Grupo Trail")
		profesor, _ = self._create_user_with_profile("profesor-trail", "profesor", "Profesor", grupo)
		corredor, perfil = self._create_user_with_profile("corredor-trail", "corredor", "Corredor", grupo)
		anterior = Ritmo.objects.create(
			usuario=corredor, tipo="trail", fecha=date(2026, 11, 30), reg_min="145", can_min="05:00",
		)
		actual = Ritmo.objects.create(usuario=corredor, tipo="trail", fecha=date(2026, 12, 1), reg_min="157")
		self.client.force_login(profesor)
		url = reverse("editar_ritmo", args=[perfil.pk, anterior.pk])
		volver = reverse("crear_ritmo", args=[perfil.pk]) + "?tipo=trail"
		datos = {
			"fecha": "2026-11-30", "distancia_test_m": "3000", "reg_min": "152", "fc_maxima_ppm": "182",
			"tipo": "runners", "can_min": "07:00",
		}
		self.assertRedirects(self.client.post(url, datos), volver)
		anterior.refresh_from_db()
		actual.refresh_from_db()
		self.assertEqual((anterior.tipo, anterior.reg_min, anterior.fc_maxima_ppm), ("trail", "152", 182))
		self.assertEqual(anterior.can_min, "05:00")
		self.assertEqual(actual.reg_min, "157")
		self.assertEqual(corredor.ritmos.count(), 2)
		self.client.force_login(corredor)
		pagina_perfil = self.client.get(reverse("perfil"))
		self.assertEqual(pagina_perfil.context["ritmo_trail"].pk, actual.pk)
		self.assertContains(pagina_perfil, "Z0: 152")

	def test_editar_ritmo_rechaza_profesor_de_otro_club_y_corredor(self):
		_, grupo_profesor = self._create_club_and_group("Club Profesor", "Grupo Profesor")
		_, grupo_corredor = self._create_club_and_group("Club Corredor", "Grupo Corredor")
		profesor, _ = self._create_user_with_profile("profesor-externo", "profesor", "Profesor", grupo_profesor)
		corredor, perfil = self._create_user_with_profile("corredor-externo", "corredor", "Corredor", grupo_corredor)
		ritmo = Ritmo.objects.create(usuario=corredor, fecha=date(2026, 12, 1), reg_min="06:15")
		url = reverse("editar_ritmo", args=[perfil.pk, ritmo.pk])
		for usuario in (profesor, corredor):
			with self.subTest(usuario=usuario.username):
				self.client.force_login(usuario)
				self.assertEqual(self.client.get(url).status_code, 403)
				response = self.client.post(url, {"fecha": "2026-12-01", "distancia_test_m": "3000", "reg_min": "05:10"})
				self.assertEqual(response.status_code, 403)
		ritmo.refresh_from_db()
		self.assertEqual(ritmo.reg_min, "06:15")

	def test_staff_puede_restablecer_password_temporal(self):
		club, grupo = self._create_club_and_group("Club Reset", "Grupo Reset")
		staff_user, _ = self._create_user_with_profile(
			username="coach-reset",
			role="profesor",
			django_group_name="Profesor",
			grupo=grupo,
		)
		runner_user, runner_perfil = self._create_user_with_profile(
			username="runner-reset",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)
		runner_perfil.must_change_password = False
		runner_perfil.save(update_fields=["must_change_password"])

		self.client.login(username=staff_user.username, password="testpass123")
		response = self.client.post(
			reverse("restablecer_password_corredor", args=[runner_perfil.id]),
		)

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "Nueva contraseña temporal")
		self.assert_private_no_store(response)
		runner_perfil.refresh_from_db()
		self.assertTrue(runner_perfil.must_change_password)
		runner_user.refresh_from_db()
		self.assertFalse(runner_user.check_password("testpass123"))

	def test_staff_no_puede_restablecer_password_de_otro_club(self):
		_, grupo_staff = self._create_club_and_group("Club Staff", "Grupo Staff")
		_, grupo_otro = self._create_club_and_group("Club Otro", "Grupo Otro")
		staff_user, _ = self._create_user_with_profile(
			username="coach-club",
			role="profesor",
			django_group_name="Profesor",
			grupo=grupo_staff,
		)
		runner_user, runner_perfil = self._create_user_with_profile(
			username="runner-otro-club",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo_otro,
		)

		self.client.login(username=staff_user.username, password="testpass123")
		response = self.client.post(
			reverse("restablecer_password_corredor", args=[runner_perfil.id]),
		)

		self.assertEqual(response.status_code, 403)
		runner_user.refresh_from_db()
		self.assertTrue(runner_user.check_password("testpass123"))

	def test_staff_puede_asignar_grupo_de_su_club(self):
		_, grupo_staff = self._create_club_and_group("Club Asignar", "Grupo Staff")
		grupo_destino = Grupo.objects.create(nombre="Grupo Destino", club=grupo_staff.club)
		staff_user, _ = self._create_user_with_profile(
			username="coach-asigna",
			role="profesor",
			django_group_name="Profesor",
			grupo=grupo_staff,
		)
		_, runner_perfil = self._create_user_with_profile(
			username="runner-asigna",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo_staff,
		)

		self.client.login(username=staff_user.username, password="testpass123")
		response = self.client.post(
			reverse("asignar_grupo", args=[runner_perfil.id]),
			{"grupo": str(grupo_destino.id)},
		)

		self.assertRedirects(response, reverse("gestion_corredores"))
		runner_perfil.refresh_from_db()
		self.assertEqual(runner_perfil.grupo_id, grupo_destino.id)

	def test_staff_no_puede_asignar_grupo_de_otro_club_manipulando_post(self):
		_, grupo_staff = self._create_club_and_group("Club Asigna Staff", "Grupo Staff")
		_, grupo_otro = self._create_club_and_group("Club Asigna Otro", "Grupo Otro")
		staff_user, _ = self._create_user_with_profile(
			username="coach-asigna-club",
			role="profesor",
			django_group_name="Profesor",
			grupo=grupo_staff,
		)
		_, runner_perfil = self._create_user_with_profile(
			username="runner-asigna-club",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo_staff,
		)

		self.client.login(username=staff_user.username, password="testpass123")
		response = self.client.post(
			reverse("asignar_grupo", args=[runner_perfil.id]),
			{"grupo": str(grupo_otro.id)},
		)

		self.assertEqual(response.status_code, 200)
		runner_perfil.refresh_from_db()
		self.assertEqual(runner_perfil.grupo_id, grupo_staff.id)
		self.assertContains(response, "El grupo seleccionado no existe.")

	def test_crear_corredor_muestra_solo_grupos_del_club(self):
		_, grupo_staff = self._create_club_and_group("Club Form Staff", "Grupo Form Staff")
		_, grupo_otro = self._create_club_and_group("Club Form Otro", "Grupo Form Otro")
		staff_user, _ = self._create_user_with_profile(
			username="coach-form-crea",
			role="profesor",
			django_group_name="Profesor",
			grupo=grupo_staff,
		)

		self.client.login(username=staff_user.username, password="testpass123")
		response = self.client.get(reverse("crear_corredor"))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, grupo_staff.nombre)
		self.assertNotContains(response, grupo_otro.nombre)

	def test_editar_corredor_muestra_solo_grupos_del_club(self):
		_, grupo_staff = self._create_club_and_group("Club Edit Staff", "Grupo Edit Staff")
		_, grupo_otro = self._create_club_and_group("Club Edit Otro", "Grupo Edit Otro")
		staff_user, _ = self._create_user_with_profile(
			username="coach-form-edita",
			role="profesor",
			django_group_name="Profesor",
			grupo=grupo_staff,
		)
		_, runner_perfil = self._create_user_with_profile(
			username="runner-form-edita",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo_staff,
		)

		self.client.login(username=staff_user.username, password="testpass123")
		response = self.client.get(reverse("editar_corredor", args=[runner_perfil.id]))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, grupo_staff.nombre)
		self.assertNotContains(response, grupo_otro.nombre)

	def test_crear_corredor_no_acepta_grupo_de_otro_club(self):
		_, grupo_staff = self._create_club_and_group("Club Crear Staff", "Grupo Crear Staff")
		_, grupo_otro = self._create_club_and_group("Club Crear Otro", "Grupo Crear Otro")
		staff_user, _ = self._create_user_with_profile(
			username="coach-crea-club",
			role="profesor",
			django_group_name="Profesor",
			grupo=grupo_staff,
		)

		self.client.login(username=staff_user.username, password="testpass123")
		response = self.client.post(
			reverse("crear_corredor"),
			{
				"username": "runner-grupo-otro",
				"first_name": "Runner",
				"last_name": "Otro",
				"email": "runner-grupo-otro@example.com",
				"grupo": str(grupo_otro.id),
				"modalidad_ritmo": "runners",
			},
		)

		self.assertEqual(response.status_code, 200)
		self.assertFalse(User.objects.filter(username="runner-grupo-otro").exists())

	def test_recuperacion_autonoma_limpia_cambio_obligatorio(self):
		_, grupo = self._create_club_and_group("Club Autonomo", "Grupo Autonomo")
		runner_user, runner_perfil = self._create_user_with_profile(
			username="runner-autonomo",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)
		runner_user.email = "runner-autonomo@example.com"
		runner_user.save(update_fields=["email"])
		runner_perfil.must_change_password = True
		runner_perfil.save(update_fields=["must_change_password"])
		uid = urlsafe_base64_encode(force_bytes(runner_user.pk))
		token = default_token_generator.make_token(runner_user)

		response = self.client.get(reverse("password_reset_confirm", args=[uid, token]))
		self.assertEqual(response.status_code, 302)
		response = self.client.post(
			response["Location"],
			{
				"new_password1": "NuevaClaveSegura123",
				"new_password2": "NuevaClaveSegura123",
			},
		)

		self.assertRedirects(response, reverse("password_reset_complete"))
		runner_perfil.refresh_from_db()
		runner_user.refresh_from_db()
		self.assertFalse(runner_perfil.must_change_password)
		self.assertTrue(runner_user.check_password("NuevaClaveSegura123"))

	def test_cumplimiento_hoy_shows_totals_for_staff(self):
		club, grupo = self._create_club_and_group("Club 10K", "10K A")
		today = timezone.localdate()

		EntrenamientoDiario.objects.create(
			grupo=grupo,
			fecha=today,
			tipo="entreno",
			titulo="Series",
			descripcion="6x800",
		)

		_, perfil_runner = self._create_user_with_profile(
			username="runner1",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)
		_, perfil_profesor = self._create_user_with_profile(
			username="coach1",
			role="profesor",
			django_group_name="Profesor",
		)
		perfil_profesor.club = club
		perfil_profesor.save(update_fields=["club"])

		entreno = EntrenamientoDiario.objects.get(grupo=grupo, fecha=today)
		CumplimientoEntrenamiento.objects.create(
			perfil=perfil_runner,
			entrenamiento=entreno,
			fecha=today,
			realizada=True,
		)

		self.client.login(username="coach1", password="testpass123")
		response = self.client.get(reverse("cumplimiento_hoy"), {"fecha": today.isoformat()})

		self.assertEqual(response.status_code, 200)
		self.assertTrue(response.context["es_hoy"])
		self.assertEqual(len(response.context["grupos_data"]), 1)
		self.assertEqual(response.context["grupos_data"][0]["total_corredores"], 1)
		self.assertEqual(response.context["grupos_data"][0]["total_realizadas"], 1)

	def test_calendario_navega_al_dia_valido_del_mes_destino(self):
		_, grupo = self._create_club_and_group("Club Navegación", "Grupo Navegación")
		corredor, _ = self._create_user_with_profile("corredor-calendario", "corredor", "Corredor", grupo)
		self.client.force_login(corredor)
		url = reverse("calendario")
		casos = (
			(date(2026, 12, 15), date(2027, 1, 15), "▶"),
			(date(2027, 1, 15), date(2026, 12, 15), "◀"),
			(date(2027, 1, 31), date(2027, 2, 28), "▶"),
			(date(2028, 1, 31), date(2028, 2, 29), "▶"),
			(date(2027, 3, 31), date(2027, 2, 28), "◀"),
			(date(2027, 5, 31), date(2027, 4, 30), "◀"),
		)
		for origen, destino, flecha in casos:
			with self.subTest(origen=origen, destino=destino):
				pagina = self.client.get(url, {"m": origen.strftime("%Y-%m"), "date": origen.isoformat()})
				destino_url = f"?m={destino:%Y-%m}&date={destino.isoformat()}"
				href = destino_url.replace("&", "&amp;")
				self.assertContains(pagina, f'<a class="cal-nav" href="{href}">{flecha}</a>')
				detalle = self.client.get(f"{url}{destino_url}")
				self.assertEqual(detalle.context["current"], destino.replace(day=1))
				self.assertEqual(detalle.context["selected"], destino)
				self.assertContains(detalle, 'class="cal-detail"')
				self.assertContains(detalle, '<div class="detail-desc">Descanso</div>', html=True)

	def test_calendario_omite_seleccion_ausente_o_fuera_del_mes(self):
		_, grupo = self._create_club_and_group("Club Selección", "Grupo Selección")
		corredor, _ = self._create_user_with_profile("corredor-seleccion", "corredor", "Corredor", grupo)
		self.client.force_login(corredor)
		url = reverse("calendario")
		for fecha in (None, "2026-12-15", "2026-01-15", "2027-02-30"):
			with self.subTest(fecha=fecha):
				consulta = {"m": "2027-01"}
				if fecha is not None:
					consulta["date"] = fecha
				pagina = self.client.get(url, consulta)
				self.assertIsNone(pagina.context["selected"])
				self.assertNotContains(pagina, 'class="cal-detail"')
				self.assertContains(pagina, '<a class="cal-nav" href="?m=2026-12">◀</a>')
				self.assertContains(pagina, '<a class="cal-nav" href="?m=2027-02">▶</a>')

	def test_calendario_muestra_el_entrenamiento_del_grupo_al_navegar(self):
		club, grupo = self._create_club_and_group("Club Consulta", "Grupo Corredor")
		otro_grupo = Grupo.objects.create(nombre="Otro grupo", club=club)
		corredor, _ = self._create_user_with_profile("corredor-consulta", "corredor", "Corredor", grupo)
		fecha = date(2027, 2, 28)
		entrenamiento = EntrenamientoDiario.objects.create(grupo=grupo, fecha=fecha, titulo="Rodaje del grupo")
		EntrenamientoDiario.objects.create(grupo=otro_grupo, fecha=fecha, titulo="Otro entrenamiento")
		EntrenamientoDiario.objects.create(grupo=grupo, fecha=date(2027, 1, 31), titulo="Entrenamiento de enero")
		self.client.force_login(corredor)
		url = reverse("calendario")
		origen = self.client.get(url, {"m": "2027-01", "date": "2027-01-31"})
		self.assertContains(origen, 'href="?m=2027-02&amp;date=2027-02-28"')
		for _ in range(2):
			pagina = self.client.get(url, {"m": "2027-02", "date": fecha.isoformat()})
			self.assertEqual(pagina.context["selected_item"], entrenamiento)
			self.assertContains(pagina, '<div class="detail-name">Rodaje del grupo</div>', html=True)
			self.assertNotContains(pagina, "Otro entrenamiento")
			self.assertNotContains(pagina, "Entrenamiento de enero")

	def test_copiar_mes_copies_only_valid_days(self):
		club, source_group = self._create_club_and_group("Club Calendario", "Origen")
		target_group = Grupo.objects.create(nombre="Destino", club=club)

		self._create_user_with_profile(
			username="admin1",
			role="admin",
			django_group_name="Admin",
			grupo=target_group,
		)

		EntrenamientoDiario.objects.create(
			grupo=source_group,
			fecha=date(2025, 1, 15),
			tipo="entreno",
			titulo="Rodaje",
			descripcion="40 min",
		)
		EntrenamientoDiario.objects.create(
			grupo=source_group,
			fecha=date(2025, 1, 31),
			tipo="entreno",
			titulo="Largo",
			descripcion="90 min",
		)

		self.client.login(username="admin1", password="testpass123")
		url = f"{reverse('copiar_mes')}?grupo={target_group.id}&month=2&year=2025"
		response = self.client.post(
			url,
			{
				"grupo_origen": source_group.id,
				"mes_origen": 1,
				"anio_origen": 2025,
			},
			follow=True,
		)

		self.assertEqual(response.status_code, 200)
		self.assertTrue(
			EntrenamientoDiario.objects.filter(grupo=target_group, fecha=date(2025, 2, 15)).exists()
		)
		self.assertEqual(
			EntrenamientoDiario.objects.filter(grupo=target_group, fecha__month=2, fecha__year=2025).count(),
			1,
		)

	def test_estadisticas_clamps_future_navigation(self):
		_, grupo = self._create_club_and_group("Club 21K", "21K B")
		user, perfil = self._create_user_with_profile(
			username="runner2",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)

		today = timezone.localdate()
		week_start = today - timedelta(days=today.weekday())
		EntrenamientoDiario.objects.create(
			grupo=grupo,
			fecha=week_start,
			tipo="entreno",
			titulo="Base",
			descripcion="50 min",
		)
		entreno = EntrenamientoDiario.objects.get(grupo=grupo, fecha=week_start)
		CumplimientoEntrenamiento.objects.create(
			perfil=perfil,
			entrenamiento=entreno,
			fecha=week_start,
			realizada=True,
		)

		future_week = (today + timedelta(days=30)).isoformat()
		future_month = (today.replace(day=1) + timedelta(days=40)).strftime("%Y-%m")

		self.client.login(username=user.username, password="testpass123")
		response = self.client.get(reverse("estadisticas"), {
			"week_start": future_week,
			"month": future_month,
		})

		self.assertEqual(response.status_code, 200)
		self.assertIsNone(response.context["next_week_start"])
		self.assertLessEqual(response.context["inicio_mes"], today.replace(day=1))

	def test_registro_actividad_guarda_cumplimiento_por_tipo(self):
		grupo = Grupo.objects.create(nombre="Grupo de entrenamiento")
		user, perfil = self._create_user_with_profile(
			username="runner3",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)
		self.client.login(username=user.username, password="testpass123")
		hoy = timezone.localdate()

		for dias, tipo in enumerate(("entreno", "carrera", "control")):
			with self.subTest(tipo=tipo):
				fecha = hoy + timedelta(days=dias)
				entrenamiento = EntrenamientoDiario.objects.create(
					grupo=grupo,
					fecha=fecha,
					tipo=tipo,
					titulo=tipo.capitalize(),
				)
				comentario = f"{tipo} completado"
				response = self.client.post(reverse("registro_actividad"), {
					"fecha": fecha.isoformat(),
					"realizada": "on",
					"comentario": comentario,
				}, follow=True)
				self.assertEqual(response.status_code, 200)

				cumplimiento = CumplimientoEntrenamiento.objects.get(
					perfil=perfil,
					entrenamiento=entrenamiento,
					fecha=fecha,
				)
				self.assertTrue(cumplimiento.realizada)
				self.assertEqual(cumplimiento.comentario, comentario)

	def test_registro_actividad_carga_con_actividad_strava_de_3_km(self):
		grupo = Grupo.objects.create(nombre="Grupo de entrenamiento")
		user, perfil = self._create_user_with_profile(
			username="runner_strava_3k",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)
		ahora = timezone.now()
		hoy = timezone.localdate(ahora)
		entrenamiento = EntrenamientoDiario.objects.create(
			grupo=grupo,
			fecha=hoy,
			tipo="control",
			titulo="Control 3K",
		)
		StravaActividad.objects.create(
			perfil=perfil,
			strava_id=991999,
			name="Control 3K",
			type="Run",
			start_date=ahora,
			distance_m=3020,
			moving_time_s=780,
		)

		self.client.login(username=user.username, password="testpass123")
		response = self.client.get(reverse("registro_actividad"), {"fecha": hoy.isoformat()})

		self.assertEqual(response.status_code, 200)
		self.assertTemplateUsed(response, "users/registro_actividad.html")
		self.assertEqual(response.context["entreno_registro"], entrenamiento)

	def test_profesor_ve_solo_corredores_de_su_club_incluso_sin_grupo(self):
		club_a, grupo_a = self._create_club_and_group("Club A", "Grupo A")
		club_b, grupo_b = self._create_club_and_group("Club B", "Grupo B")

		profesor_user, profesor_perfil = self._create_user_with_profile(
			username="prof-a",
			role="profesor",
			django_group_name="Profesor",
		)
		profesor_perfil.club = club_a
		profesor_perfil.save(update_fields=["club"])

		_, runner_a_group = self._create_user_with_profile(
			username="runner-a-group",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo_a,
		)
		runner_a_group.refresh_from_db()

		_, runner_a_nogroup = self._create_user_with_profile(
			username="runner-a-nogroup",
			role="corredor",
			django_group_name="Corredor",
		)
		runner_a_nogroup.club = club_a
		runner_a_nogroup.save(update_fields=["club"])

		_, runner_b_nogroup = self._create_user_with_profile(
			username="runner-b-nogroup",
			role="corredor",
			django_group_name="Corredor",
		)
		runner_b_nogroup.club = club_b
		runner_b_nogroup.save(update_fields=["club"])

		self.client.login(username=profesor_user.username, password="testpass123")
		response = self.client.get(reverse("gestion_corredores"))

		self.assertEqual(response.status_code, 200)
		corredores = response.context["corredores"]
		usernames = {c.usuario.username for c in corredores}
		self.assertIn("runner-a-group", usernames)
		self.assertIn("runner-a-nogroup", usernames)
		self.assertNotIn("runner-b-nogroup", usernames)

	def test_profesor_no_puede_editar_corredor_de_otro_club(self):
		club_a, grupo_a = self._create_club_and_group("Club A", "Grupo A")
		club_b, grupo_b = self._create_club_and_group("Club B", "Grupo B")

		profesor_user, profesor_perfil = self._create_user_with_profile(
			username="prof-b",
			role="profesor",
			django_group_name="Profesor",
		)
		profesor_perfil.club = club_a
		profesor_perfil.save(update_fields=["club"])

		_, runner_b = self._create_user_with_profile(
			username="runner-b",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo_b,
		)

		self.client.login(username=profesor_user.username, password="testpass123")
		response = self.client.get(reverse("editar_corredor", args=[runner_b.id]))

		self.assertEqual(response.status_code, 403)

	def test_profesor_ve_solo_grupos_de_su_club_en_gestion_grupos(self):
		club_a, grupo_a = self._create_club_and_group("Club A", "Grupo A")
		club_b, grupo_b = self._create_club_and_group("Club B", "Grupo B")

		profesor_user, profesor_perfil = self._create_user_with_profile(
			username="prof-grupos",
			role="profesor",
			django_group_name="Profesor",
		)
		profesor_perfil.club = club_a
		profesor_perfil.save(update_fields=["club"])

		self.client.login(username=profesor_user.username, password="testpass123")
		response = self.client.get(reverse("gestion_grupos"))

		self.assertEqual(response.status_code, 200)
		grupos = response.context["grupos"]
		self.assertEqual(list(grupos.values_list("nombre", flat=True)), ["Grupo A"])

	def test_signal_assigns_club_on_user_creation(self):
		# Comprueba que la señal crea el perfil y le asigna un club.
		club = Club.objects.create(nombre="Signal Club")
		user = User.objects.create_user(username="signal_user", password="pw123")
		perfil = Perfil.objects.get(usuario=user)
		self.assertIsNotNone(perfil.club)
		self.assertEqual(perfil.club.id, club.id)

	def test_crear_corredor_assigns_club_from_profesor(self):
		club, grupo = self._create_club_and_group("Prof Club", "Prof Grupo")
		profesor_user, profesor_perfil = self._create_user_with_profile(
			username="prof-create",
			role="profesor",
			django_group_name="Profesor",
		)
		profesor_perfil.club = club
		profesor_perfil.save(update_fields=["club"])

		self.client.login(username=profesor_user.username, password="testpass123")
		response = self.client.post(reverse("crear_corredor"), {
			"username": "new_runner",
			"first_name": "Nuevo",
			"last_name": "Corredor",
			"email": "new@runner.test",
			"grupo": grupo.id,
			"meta_actual": "Meta",
			"mejor_marca": "00:00",
			"modalidad_ritmo": "runners",
		}, follow=True)
		self.assertEqual(response.status_code, 200)
		self.assertTemplateUsed(response, "users/crear_corredor_ok.html")
		self.assert_private_no_store(response)
		perfil = Perfil.objects.get(usuario__username="new_runner")
		self.assertIsNotNone(perfil.club)
		self.assertEqual(perfil.club.id, club.id)

	def test_profesor_no_accede_a_cumplidos_de_otro_club(self):
		club_a, grupo_a = self._create_club_and_group("Club A", "Grupo A")
		club_b, grupo_b = self._create_club_and_group("Club B", "Grupo B")

		profesor_user, profesor_perfil = self._create_user_with_profile(
			username="prof-cumplidos",
			role="profesor",
			django_group_name="Profesor",
		)
		profesor_perfil.club = club_a
		profesor_perfil.save(update_fields=["club"])

		entreno_b = EntrenamientoDiario.objects.create(
			grupo=grupo_b,
			fecha=timezone.localdate(),
			tipo="entreno",
			titulo="Plan B",
			descripcion="test",
		)

		self.client.login(username=profesor_user.username, password="testpass123")
		response = self.client.get(reverse("cumplimiento_cumplidos", args=[grupo_b.id]))

		self.assertEqual(response.status_code, 404)

	# INICIO - Cobertura del aislamiento de Strava
	@override_settings(STRAVA_ENABLED=False)
	def test_strava_disabled_preserves_tokens_and_skips_network_and_auto_marking(self):
		from .views import _strava_refresh_token, _strava_sync_latest_activities

		grupo = Grupo.objects.create(nombre="Strava disabled")
		user, perfil = self._create_user_with_profile(
			username="runner_strava_disabled",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)
		perfil.strava_access_token = "fake-access-token"
		perfil.strava_refresh_token = "fake-refresh-token"
		perfil.save(update_fields=["strava_access_token", "strava_refresh_token"])
		self.client.force_login(user)
		session = self.client.session
		session["strava_oauth_state"] = "fake-state"
		session.save()

		with (
			patch("users.views.requests.get") as get,
			patch("users.views.requests.post") as post,
			patch("users.views._auto_mark_cumplimiento_from_strava") as home_auto_mark,
			patch("users.management.commands.auto_cumplimiento_strava._auto_mark_cumplimiento_from_strava") as command_auto_mark,
		):
			self.assertFalse(_strava_refresh_token(perfil))
			self.assertFalse(_strava_sync_latest_activities(perfil))

			for route in ("strava_login", "strava_callback", "actividad", "strava_disconnect", "strava_delete_data"):
				with self.subTest(route=route):
					url = reverse(route)
					if route in {"strava_disconnect", "strava_delete_data"}:
						response = self.client.post(url)
					else:
						response = self.client.get(url, {"code": "fake-code", "state": "fake-state"})
					self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)

			response = self.client.get(reverse("home"))
			for route in ("strava_login", "actividad", "strava_disconnect", "strava_delete_data"):
				self.assertNotContains(response, f'"{reverse(route)}"')

			call_command("auto_cumplimiento_strava", verbosity=0)

		get.assert_not_called()
		post.assert_not_called()
		home_auto_mark.assert_not_called()
		command_auto_mark.assert_not_called()
		perfil.refresh_from_db()
		self.assertEqual(perfil.strava_access_token, "fake-access-token")
		self.assertEqual(perfil.strava_refresh_token, "fake-refresh-token")

	@override_settings(STRAVA_ENABLED=True)
	def test_strava_disconnect_revokes_token_when_enabled(self):
		user, perfil = self._create_user_with_profile(
			username="runner_strava_disconnect",
			role="corredor",
			django_group_name="Corredor",
		)
		perfil.strava_access_token = "fake-access-token"
		perfil.strava_refresh_token = "fake-refresh-token"
		perfil.strava_athlete_id = 900
		perfil.save(update_fields=["strava_access_token", "strava_refresh_token", "strava_athlete_id"])
		activity = StravaActividad.objects.create(perfil=perfil, strava_id=901)
		self.client.force_login(user)

		with patch("users.views.requests.post") as post:
			post.side_effect = requests.Timeout
			self.client.post(reverse("strava_disconnect"))
			perfil.refresh_from_db()
			self.assertEqual(perfil.strava_access_token, "fake-access-token")
			post.reset_mock(side_effect=True)
			response = self.client.post(reverse("strava_disconnect"))

		self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
		post.assert_called_once()
		self.assertTrue(post.call_args.args[0].endswith("/oauth/revoke"))
		self.assertEqual(post.call_args.kwargs["data"], {"token": "fake-refresh-token"})
		perfil.refresh_from_db()
		self.assertIsNone(perfil.strava_access_token)
		self.assertIsNone(perfil.strava_refresh_token)
		self.assertEqual(perfil.strava_athlete_id, 900)
		self.assertTrue(StravaActividad.objects.filter(pk=activity.pk, perfil=perfil).exists())

	@override_settings(STRAVA_ENABLED=True)
	def test_strava_delete_data_requires_post(self):
		grupo = Grupo.objects.create(nombre="Delete Data Group")
		user, _ = self._create_user_with_profile(
			username="runner_delete_get",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)

		self.client.login(username=user.username, password="testpass123")
		response = self.client.get(reverse("strava_delete_data"))

		self.assertEqual(response.status_code, 403)

	@override_settings(STRAVA_ENABLED=True)
	def test_strava_delete_data_clears_tokens_and_local_activities(self):
		grupo = Grupo.objects.create(nombre="Delete Data Group 2")
		user, perfil = self._create_user_with_profile(
			username="runner_delete_post",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)

		perfil.strava_access_token = "access-123"
		perfil.strava_refresh_token = "refresh-123"
		perfil.strava_expires_at = 1893456000
		perfil.strava_athlete_id = 445566
		perfil.save(update_fields=[
			"strava_access_token",
			"strava_refresh_token",
			"strava_expires_at",
			"strava_athlete_id",
		])

		StravaActividad.objects.create(
			perfil=perfil,
			strava_id=993001,
			name="Actividad a borrar",
			type="Run",
			start_date=timezone.now(),
			distance_m=5000,
			moving_time_s=1500,
		)

		self.client.login(username=user.username, password="testpass123")
		with patch("users.views.requests.post") as mock_post:
			response = self.client.post(reverse("strava_delete_data"), follow=True)

		self.assertEqual(response.status_code, 200)
		mock_post.assert_called_once()

		perfil.refresh_from_db()
		self.assertIsNone(perfil.strava_access_token)
		self.assertIsNone(perfil.strava_refresh_token)
		self.assertIsNone(perfil.strava_expires_at)
		self.assertIsNone(perfil.strava_athlete_id)
		self.assertEqual(StravaActividad.objects.filter(perfil=perfil).count(), 0)

	@override_settings(
		STRAVA_ENABLED=True, STRAVA_REDIRECT_URI="http://localhost:8766/strava/callback/",
	)
	def test_strava_login_sets_oauth_state_in_session(self):
		grupo = Grupo.objects.create(nombre="State Group")
		user, _ = self._create_user_with_profile(
			username="runner_state_login",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)

		self.client.login(username=user.username, password="testpass123")
		response = self.client.get(reverse("strava_login"))

		self.assertEqual(response.status_code, 302)
		self.assert_private_no_store(response)
		self.assert_basic_csp(response)
		params = parse_qs(urlsplit(response.url).query)
		self.assertEqual(params["redirect_uri"], ["http://localhost:8766/strava/callback/"])
		self.assertEqual(params["state"], [self.client.session["strava_oauth_state"]])

	@override_settings(STRAVA_ENABLED=True)
	def test_strava_callback_rejects_invalid_state(self):
		grupo = Grupo.objects.create(nombre="State Group 2")
		user, perfil = self._create_user_with_profile(
			username="runner_state_callback",
			role="corredor",
			django_group_name="Corredor",
			grupo=grupo,
		)

		self.client.login(username=user.username, password="testpass123")
		session = self.client.session
		session["strava_oauth_state"] = "expected-state"
		session.save()

		with patch("users.views.requests.post") as mock_post:
			response = self.client.get(reverse("strava_callback"), {
				"code": "code123",
				"state": "wrong-state",
			})

		self.assertEqual(response.status_code, 302)
		self.assertEqual(response.url, reverse("home"))
		self.assert_private_no_store(response)
		mock_post.assert_not_called()
		perfil.refresh_from_db()
		self.assertIsNone(perfil.strava_access_token)

	@override_settings(STRAVA_ENABLED=True)
	def test_strava_callback_requires_activity_access_and_saves_valid_tokens_once(self):
		user, perfil = self._create_user_with_profile("runner_callback", "corredor", "Corredor")
		self.client.force_login(user)
		url = reverse("strava_callback")
		params = {"code": "fake-code", "state": "expected-state", "scope": "read"}

		with patch("users.views.requests.post") as post:
			session = self.client.session
			session["strava_oauth_state"] = "expected-state"
			session.save()
			self.client.get(url, params)
			post.assert_not_called()
			perfil.refresh_from_db()
			self.assertIsNone(perfil.strava_access_token)

			session = self.client.session
			session["strava_oauth_state"] = "expected-state"
			session.save()
			params["scope"] = "read,activity:read_all"
			post.return_value.status_code = 200
			post.return_value.json.return_value = {
				"access_token": "new-access", "refresh_token": "new-refresh",
				"expires_at": 1893456000, "athlete": {"id": 400},
			}
			respuesta = self.client.get(url, params)
			self.assertRedirects(respuesta, reverse("home"), fetch_redirect_response=False)
			self.assert_private_no_store(respuesta)
			self.client.get(url, params)
			post.assert_called_once()

		perfil.refresh_from_db()
		self.assertEqual(perfil.strava_access_token, "new-access")
		self.assertEqual(perfil.strava_refresh_token, "new-refresh")
		self.assertEqual(perfil.strava_expires_at, 1893456000)
		self.assertEqual(perfil.strava_athlete_id, 400)

	@override_settings(STRAVA_ENABLED=True)
	def test_strava_activity_refreshes_imports_idempotently_and_preserves_ownership(self):
		user, perfil = self._create_user_with_profile("runner_import", "corredor", "Corredor")
		_, other = self._create_user_with_profile("other_runner", "corredor", "Corredor")
		perfil.strava_access_token = "expired-access"
		perfil.strava_refresh_token = "old-refresh"
		perfil.strava_expires_at = 1
		perfil.save()
		StravaActividad.objects.create(perfil=other, strava_id=600, name="Actividad ajena")
		self.client.force_login(user)
		url = reverse("actividad")

		with patch("users.views.requests.post") as post, patch("users.views.requests.get") as get:
			post.return_value.status_code = 200
			post.return_value.json.return_value = {
				"access_token": "fresh-access", "refresh_token": "rotated-refresh",
				"expires_at": 1893456000,
			}
			get.return_value.status_code = 200
			get.return_value.json.return_value = [
				{
					"id": 500, "name": "Actividad propia", "distance": 3000,
					"start_date": timezone.now().isoformat(),
				},
				{"id": 600, "name": "Actividad ajena"},
			]
			for _ in range(2):
				response = self.client.get(url)
				self.assertContains(response, 'class="act-card"')
				self.assertEqual([row.strava_id for row in response.context["actividades"]], [500])
			post.assert_called_once()
			self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer fresh-access")
			get.side_effect = requests.Timeout
			response = self.client.get(url)
			self.assertContains(response, 'class="act-card"')
			self.assertEqual([row.strava_id for row in response.context["actividades"]], [500])

		perfil.refresh_from_db()
		self.assertEqual(perfil.strava_refresh_token, "rotated-refresh")
		self.assertEqual(StravaActividad.objects.filter(perfil=perfil, strava_id=500).count(), 1)
		self.assertTrue(StravaActividad.objects.filter(perfil=other, strava_id=600).exists())
	# FIN - Cobertura del aislamiento de Strava

