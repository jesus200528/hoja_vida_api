
from database import conectar_bd
from werkzeug.security import generate_password_hash
from getpass import getpass
from dotenv import load_dotenv


load_dotenv()


def crear_admin():

    print("\n===== CREAR ADMINISTRADOR =====\n")

    nombre = input("Ingrese el nombre del administrador: ").strip()
    correo = input("Ingrese el correo del administrador: ").strip().lower()

    # Validar campos vacíos
    if not nombre or not correo:
        print("El nombre y el correo son obligatorios.")
        return

    # Solicitar contraseña
    password = getpass("Ingrese la contraseña del administrador: ")
    confirmar_password = getpass("Confirme la contraseña: ")

    # Validar longitud
    if len(password) < 8:
        print("La contraseña debe tener al menos 8 caracteres.")
        return

    # Confirmar contraseña
    if password != confirmar_password:
        print("Las contraseñas no coinciden.")
        return

    conexion = None
    cursor = None

    try:

        conexion = conectar_bd()
        cursor = conexion.cursor()

        # Verificar si el correo ya existe
        cursor.execute(
            "SELECT id FROM usuarios WHERE correo = %s",
            (correo,)
        )

        existente = cursor.fetchone()

        if existente:
            print("El correo ya está registrado.")
            return

        # Cifrar contraseña
        password_hash = generate_password_hash(password)

        # Registrar administrador
        sql = """
            INSERT INTO usuarios
            (nombre, correo, password, rol, estado)
            VALUES (%s, %s, %s, %s, %s)
        """

        cursor.execute(
            sql,
            (nombre, correo, password_hash, 'reclutador', 1)
        )

        conexion.commit()

        print("\nAdministrador creado exitosamente.")
        print("Correo:", correo)
        print("Rol: reclutador")
        print("Estado: activo")

    except Exception as error:

        if conexion:
            conexion.rollback()

        print(f"Error al crear el administrador: {error}")

    finally:

        if cursor:
            cursor.close()

        if conexion:
            conexion.close()


if __name__ == "__main__":
    crear_admin()
