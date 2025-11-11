import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from gspread_dataframe import get_as_dataframe, set_with_dataframe
import hashlib
from datetime import datetime, timedelta
import os, json

# ==========================
# ⚙️ CONFIGURACIÓN GENERAL
# ==========================
st.set_page_config(page_title="Panel de Comerciantes", layout="wide", page_icon="💼")

# 🌌 Estilo Galaxia Neón
st.markdown("""
<style>
body {
    background: radial-gradient(circle at top, #050014, #0b001f, #120033);
    color: #e2e2e2;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #090021, #0e0033);
    color: white;
}
h1, h2, h3, h4 {
    color: #39ff14 !important;
    text-shadow: 0 0 10px #39ff14, 0 0 20px #00ffff;
}
.stButton>button {
    background: linear-gradient(90deg, #00ffff, #8a2be2);
    color: white;
    border-radius: 10px;
    border: none;
    box-shadow: 0 0 15px #00ffff;
    transition: all 0.3s ease;
}
.stButton>button:hover {
    background: linear-gradient(90deg, #8a2be2, #00ffff);
    transform: scale(1.05);
}
</style>
""", unsafe_allow_html=True)

# ==========================
# 🔐 CONEXIÓN GOOGLE SHEETS (CORREGIDO)
# ==========================
def conectar_google():
    try:
        SCOPES = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]

        # ✅ 1️⃣ Primero intentamos leer desde las variables de entorno (Streamlit Cloud)
        if "GOOGLE_CREDENTIALS" in os.environ:
            creds_json = os.environ["GOOGLE_CREDENTIALS"]
            creds_dict = json.loads(creds_json)
            creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)

        # ✅ 2️⃣ Si no hay variable, usamos el archivo local
        elif os.path.exists("client_secret.json"):
            creds = Credentials.from_service_account_file("client_secret.json", scopes=SCOPES)
        else:
            st.error("❌ No se encontró credencial de Google. Sube `client_secret.json` o configura la variable GOOGLE_CREDENTIALS.")
            return None

        cliente = gspread.authorize(creds)
        return cliente

    except Exception as e:
        st.error(f"Error de autenticación con Google: {e}")
        return None


# ==========================
# 📄 FUNCIONES DE HOJA
# ==========================
def obtener_datos(hoja):
    try:
        df = get_as_dataframe(hoja, evaluate_formulas=True, dtype=str).fillna("")
        df.columns = df.columns.str.strip().str.upper()
        columnas = ["NOMBRES Y APELLIDOS", "CEDULA", "CELULAR", "ACTIVIDAD", "PUNTO DE VENTA", 
                    "HORARIO", "DIRECCION", "NACIONALIDAD", "OBSERVACIÓN", "MARCELINENSES"]
        for col in columnas:
            if col not in df.columns:
                df[col] = ""
        df = df[columnas]
        return df
    except Exception as e:
        st.error(f"Error al leer hoja: {e}")
        return pd.DataFrame()

def guardar_datos(hoja, df):
    try:
        hoja.clear()
        set_with_dataframe(hoja, df)
        st.success("✅ Cambios guardados correctamente.")
    except Exception as e:
        st.error(f"Error al guardar datos: {e}")

# ==========================
# ⚙️ CONFIGURACIÓN DEL ID DE SHEETS
# ==========================
CONFIG_PATH = "config.json"

def cargar_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r") as f:
            return json.load(f)
    return {}

def guardar_config(data):
    with open(CONFIG_PATH, "w") as f:
        json.dump(data, f, indent=4)

config = cargar_config()
GOOGLE_SHEET_ID = config.get("GOOGLE_SHEET_ID", "")

# ==========================
# 🔑 GESTIÓN DE USUARIOS
# ==========================
USUARIOS_PATH = "usuarios/usuarios.json"

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def cargar_usuarios():
    if not os.path.exists("usuarios"):
        os.makedirs("usuarios")

    if not os.path.exists(USUARIOS_PATH):
        admin_default = {
            "klk_plaga": {
                "password": hash_password("admin001@08"),
                "rol": "admin",
                "bloqueado_hasta": None
            }
        }
        with open(USUARIOS_PATH, "w") as f:
            json.dump(admin_default, f, indent=4)
        return admin_default

    with open(USUARIOS_PATH, "r") as f:
        return json.load(f)

def guardar_usuarios():
    with open(USUARIOS_PATH, "w") as f:
        json.dump(usuarios, f, indent=4, default=str)

usuarios = cargar_usuarios()

def verificar_usuario(usuario, password):
    if usuario in usuarios:
        user = usuarios[usuario]
        if user["bloqueado_hasta"] and user["bloqueado_hasta"] != "None":
            try:
                if datetime.now() < datetime.fromisoformat(user["bloqueado_hasta"]):
                    st.error("🚫 Usuario temporalmente bloqueado.")
                    return False
            except:
                pass
        return user["password"] == hash_password(password)
    return False

def agregar_usuario(usuario, password, rol="usuario"):
    if usuario not in usuarios:
        usuarios[usuario] = {
            "password": hash_password(password),
            "rol": rol,
            "bloqueado_hasta": None
        }
        guardar_usuarios()
        st.success(f"✅ Usuario '{usuario}' creado con rol '{rol}'.")
    else:
        st.warning("⚠️ Este usuario ya existe.")

def eliminar_usuario(usuario):
    if usuario in usuarios:
        if usuarios[usuario]["rol"] == "admin":
            st.warning("⚠️ No puedes eliminar al admin principal.")
            return
        del usuarios[usuario]
        guardar_usuarios()
        st.success(f"🗑️ Usuario '{usuario}' eliminado correctamente.")
    else:
        st.warning("⚠️ Usuario no encontrado.")

def bloquear_usuario(usuario, minutos=0, horas=0):
    if usuario in usuarios and usuarios[usuario]["rol"] != "admin":
        duracion = timedelta(minutes=minutos, hours=horas)
        usuarios[usuario]["bloqueado_hasta"] = (datetime.now() + duracion).isoformat()
        guardar_usuarios()
        st.success(f"🔒 Usuario '{usuario}' bloqueado por {horas}h {minutos}min.")
    else:
        st.warning("⚠️ No puedes bloquear al admin o a un usuario inexistente.")

def desbloquear_usuario(usuario):
    if usuario in usuarios:
        usuarios[usuario]["bloqueado_hasta"] = None
        guardar_usuarios()
        st.success(f"✅ Usuario '{usuario}' ha sido desbloqueado.")
    else:
        st.warning("⚠️ Usuario no encontrado.")

# ==========================
# 🧮 APLICACIÓN PRINCIPAL
# ==========================
def panel(usuario, rol):
    global GOOGLE_SHEET_ID

    st.title("💼 Panel de Comerciantes")

    with st.expander("⚙️ Configuración de Hoja de Cálculo"):
        sheet_input = st.text_input("🆔 ID de Google Sheets", GOOGLE_SHEET_ID)
        if st.button("Guardar ID"):
            config["GOOGLE_SHEET_ID"] = sheet_input.strip()
            guardar_config(config)
            GOOGLE_SHEET_ID = sheet_input.strip()
            st.success("✅ ID guardado correctamente.")
            st.rerun()

    if not GOOGLE_SHEET_ID:
        st.warning("⚠️ Ingresa el ID de tu hoja para continuar.")
        return

    cliente = conectar_google()
    if not cliente:
        return

    try:
        hoja = cliente.open_by_key(GOOGLE_SHEET_ID).sheet1
    except Exception as e:
        st.error(f"❌ No se pudo acceder a la hoja: {e}")
        return

    df = obtener_datos(hoja)

    busqueda = st.text_input("🔍 Buscar comerciante por nombre o cédula:")
    if busqueda:
        df = df[df.apply(lambda x: busqueda.lower() in x.astype(str).str.lower().to_string(), axis=1)]

    st.dataframe(df, use_container_width=True)

    st.subheader("➕ Añadir / Editar Comerciante")
    with st.form("form_comerciante", clear_on_submit=True):
        datos = {
            "NOMBRES Y APELLIDOS": st.text_input("NOMBRES Y APELLIDOS"),
            "CEDULA": st.text_input("CÉDULA"),
            "CELULAR": st.text_input("CELULAR"),
            "ACTIVIDAD": st.text_input("ACTIVIDAD"),
            "PUNTO DE VENTA": st.text_input("PUNTO DE VENTA"),
            "HORARIO": st.text_input("HORARIO"),
            "DIRECCION": st.text_input("DIRECCIÓN"),
            "NACIONALIDAD": st.text_input("NACIONALIDAD"),
            "OBSERVACIÓN": st.text_input("OBSERVACIÓN"),
            "MARCELINENSES": st.text_input("MARCELINENSES")
        }

        if st.form_submit_button("💾 Guardar Comerciante"):
            nuevo = pd.DataFrame([datos])
            df = pd.concat([df, nuevo], ignore_index=True)
            guardar_datos(hoja, df)
            st.rerun()

    if rol in ["admin", "usuario"]:
        st.subheader("🗑️ Eliminar Comerciante")
        cedula_eliminar = st.text_input("Ingrese la CÉDULA del comerciante a eliminar:")
        if st.button("Eliminar"):
            if cedula_eliminar in df["CEDULA"].values:
                df = df[df["CEDULA"] != cedula_eliminar]
                guardar_datos(hoja, df)
                st.rerun()
            else:
                st.warning("⚠️ No se encontró ese comerciante.")

    if rol == "admin":
        st.subheader("👥 Gestión de Usuarios")
        st.table(pd.DataFrame([
            {"Usuario": u, "Rol": d["rol"], "Bloqueado hasta": d["bloqueado_hasta"]}
            for u, d in usuarios.items()
        ]))

        st.write("➕ Crear nuevo usuario")
        nuevo_user = st.text_input("Nuevo usuario:")
        nuevo_pass = st.text_input("Contraseña:", type="password")
        nuevo_rol = st.selectbox("Rol", ["usuario", "admin"])
        if st.button("Crear usuario"):
            agregar_usuario(nuevo_user, nuevo_pass, nuevo_rol)
            st.rerun()

        st.write("🔒 Bloquear usuario temporalmente")
        user_bloquear = st.text_input("Usuario a bloquear:")
        horas_bloqueo = st.number_input("Horas", 0, 24, 0)
        minutos_bloqueo = st.number_input("Minutos", 0, 59, 0)
        if st.button("Bloquear usuario"):
            bloquear_usuario(user_bloquear, minutos_bloqueo, horas_bloqueo)
            st.rerun()

        st.write("🔓 Desbloquear usuario")
        user_desbloquear = st.text_input("Usuario a desbloquear:")
        if st.button("Desbloquear usuario"):
            desbloquear_usuario(user_desbloquear)
            st.rerun()

        st.write("🗑️ Eliminar usuario")
        user_eliminar = st.text_input("Usuario a eliminar:")
        if st.button("Eliminar usuario"):
            eliminar_usuario(user_eliminar)
            st.rerun()

# ==========================
# 🚪 LOGIN
# ==========================
st.sidebar.title("🔐 Inicio de Sesión")
usuario = st.sidebar.text_input("Usuario")
password = st.sidebar.text_input("Contraseña", type="password")

if st.sidebar.button("Iniciar sesión"):
    if verificar_usuario(usuario, password):
        st.session_state["usuario"] = usuario
        st.session_state["rol"] = usuarios[usuario]["rol"]
        st.rerun()
    else:
        st.sidebar.error("❌ Credenciales incorrectas o usuario bloqueado.")

if "usuario" in st.session_state:
    st.sidebar.success(f"✅ Sesión activa: {st.session_state['usuario']}")
    if st.sidebar.button("Cerrar sesión"):
        del st.session_state["usuario"]
        del st.session_state["rol"]
        st.rerun()
    panel(st.session_state["usuario"], st.session_state["rol"])
else:
    st.info("👈 Inicia sesión para acceder al panel.")

