USERNAME =  "49265140"
PASSWORD =  "rrhhPAGALACOCA-1KG"




from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
import time
from datetime import datetime
import pytz


# 🔹 Esperar hasta hora específica antes de ejecutar reservas
hora_objetivo = datetime(2025, 3, 21, 12, 51, 0)
zona_horaria = pytz.timezone('Europe/Madrid')
hora_objetivo = zona_horaria.localize(hora_objetivo)

print(f"⏳ Esperando hasta la hora programada: {hora_objetivo.strftime('%Y-%m-%d %H:%M:%S %Z%z')}")

while datetime.now(zona_horaria) < hora_objetivo:
    time.sleep(10)

print("🚀 ¡Hora alcanzada, iniciando reserva automática!")

from datetime import datetime

with open("log_reserva.txt", "a") as log:
    log.write(f"[{datetime.now()}] Script ejecutado correctamente.\\n")

# Datos de acceso
URL = "https://cas.upv.es/cas/login?service=https%3A%2F%2Fwww.upv.es%2Fpls%2Fsoalu%2Fsic_intracas.app_intranet%3FP_CUA%3Dmiupv"

# Configurar Selenium con Firefox
options = webdriver.FirefoxOptions()
options.add_argument("--start-maximized")

# Iniciar el navegador
driver = webdriver.Firefox(options=options)

try:
    # 🔹 PASO 1: Iniciar sesión en la UPV
    driver.get(URL)
    time.sleep(3)

    username_input = driver.find_element(By.ID, "username")
    password_input = driver.find_element(By.ID, "password")
    username_input.send_keys(USERNAME)
    password_input.send_keys(PASSWORD)
    password_input.send_keys(Keys.RETURN)

    # Esperar la redirección después del login
    time.sleep(5)

    # 🔹 PASO 2: Acceder a la Intranet
    try:
        intranet_link = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, "//a[@class='titularEspecial' and contains(@title, 'Intranet Personal')]"))
        )
        intranet_link.click()
        print("✅ Acceso a Intranet realizado correctamente.")

    except:
        print("⚠️ No se pudo hacer clic en Intranet con XPATH. Probando otras opciones...")
        
        try:
            intranet_link = driver.find_element(By.PARTIAL_LINK_TEXT, "Intranet")
            intranet_link.click()
            print("✅ Acceso a Intranet realizado con PARTIAL_LINK_TEXT.")

        except:
            print("⚠️ No se pudo hacer clic en Intranet. Probando con JavaScript...")
            driver.execute_script("arguments[0].click();", intranet_link)

    # Esperar a que cargue la Intranet
    time.sleep(5)

    # 🔹 PASO 3: Acceder a "Activities and Schools"
    try:
        activities_link = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.LINK_TEXT, "Activities and Schools: weekly booking and registration / Check for Availability"))
        )
        activities_link.click()
        print("✅ Clic en 'Activities and Schools' realizado correctamente.")

    except:
        print("⚠️ No se encontró el enlace por texto exacto. Probando otra estrategia...")

        try:
            activities_link = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//a[contains(@title, 'Activities and Schools')]"))
            )
            activities_link.click()
            print("✅ Clic en 'Activities and Schools' realizado con XPATH.")

        except:
            print("⚠️ No se encontró con XPATH. Probando si está dentro de un iframe...")

            try:
                iframe = driver.find_element(By.TAG_NAME, "iframe")
                driver.switch_to.frame(iframe)
                print("🔄 Se ha cambiado al iframe.")

                activities_link = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//a[contains(@title, 'Activities and Schools')]"))
                )
                activities_link.click()
                print("✅ Clic en 'Activities and Schools' dentro del iframe realizado correctamente.")

                # Volver al contenido principal
                driver.switch_to.default_content()

            except:
                print("❌ ERROR: Ninguna solución ha funcionado.")

    # Esperar a que la página de selección de actividades cargue
    time.sleep(5)

    # 🔹 PASO 4: Seleccionar "ACTIVIDADES" en el desplegable de "Program"
    try:
        program_dropdown = Select(driver.find_element(By.NAME, "tipoact"))
        program_dropdown.select_by_visible_text("ACTIVIDADES")
        print("✅ Seleccionado 'ACTIVIDADES' en Program.")
    except:
        print("❌ No se pudo seleccionar 'ACTIVIDADES' en Program.")

    # Esperar a que el segundo desplegable se actualice
    time.sleep(3)

    # 🔹 PASO 5: Seleccionar "MUSCULACIÓN" en el desplegable de "Activity"
    try:
        activity_dropdown = Select(driver.find_element(By.NAME, "acti"))
        activity_dropdown.select_by_visible_text("MUSCULACIÓN")
        print("✅ Seleccionado 'MUSCULACIÓN' en Activity.")
    except:
        print("❌ No se pudo seleccionar 'MUSCULACIÓN' en Activity.")

    # Esperar a que aparezcan los horarios disponibles
    time.sleep(3)

    # 🔹 PASO 6: Hacer clic en el botón de reserva con reintentos automáticos
 # 🔹 PASO 6: Hacer clic en los botones de reserva con reintentos automáticos (todas las actividades indicadas)
 
    # posar ací tots els codis que vulga:
    codigos_actividades = ["MUS074"]   # Añade o cambia aquí los códigos específicos que buscas
    codigos_pendientes = set(codigos_actividades)  # Seguimiento de actividades pendientes de reservar

    while codigos_pendientes:
        for codigo in list(codigos_pendientes):
            xpath_boton = f"//a[contains(@href, 'sic_depact.HSemActMatri') and contains(text(), '{codigo}')]"
            try:
                reserva_button = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, xpath_boton))
                )
                reserva_button.click()
                print(f"✅ Reserva realizada correctamente para el código: {codigo}")
                codigos_pendientes.remove(codigo)

                time.sleep(2)  # Pequeña espera tras clic exitoso

            except Exception as e:
                print(f"⚠️ No hay hueco disponible todavía para {codigo}, probando el siguiente...")

        if codigos_pendientes:
            print(f"🔄 Quedan pendientes {codigos_pendientes}, refrescando en 5 segundos...")
            time.sleep(5)
            driver.refresh()

            # Repetir pasos previos después de refrescar
            try:
                program_dropdown = Select(WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.NAME, "tipoact"))))
                program_dropdown.select_by_visible_text("ACTIVIDADES")

                time.sleep(2)

                activity_dropdown = Select(WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.NAME, "acti"))))
                activity_dropdown.select_by_visible_text("MUSCULACIÓN")

                time.sleep(2)

            except Exception as inner_e:
                print(f"❌ Error al intentar reestablecer los filtros después de refrescar: {inner_e}")
except Exception as e:
    print(f"❌ Error: {e}")
finally:
    # Esperar unos segundos antes de cerrar
    time.sleep(5)
    driver.quit()