
from flask import Flask, request, jsonify
from flask_cors import CORS
from database import conectar_bd
from dotenv import load_dotenv
import os

load_dotenv()

from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity,
    get_jwt
)

from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY')

if not app.config['JWT_SECRET_KEY']:
    raise RuntimeError("No se encontro JWT_SECRET_KEY en el archivo .env")

jwt = JWTManager(app)
CORS(app, origins=["http://localhost:5173"])


def rol_requerido(rol):
    def decorador(funcion):
        @wraps(funcion)
        @jwt_required()
        def wrapper(*args, **kwargs):
            claims = get_jwt()
            if claims.get('rol') != rol:
                return jsonify({"mensaje": "No tiene permiso para acceder"}), 403
            return funcion(*args, **kwargs)
        return wrapper
    return decorador


@app.route('/probar')
def probar():
    conec = conectar_bd()
    if conec.is_connected():
        conec.close()
    return 'Conexión exitosa a la base de datos'



# REGISTRAR USUARIO

@app.route("/api/registrousuario", methods=["POST"])
def registrar_usuario():

    datos = request.get_json()

    if not datos:
        return {"mensaje": "No se recibieron datos"}, 400

    nombre = datos.get("nombre", "").strip()
    correo = datos.get("correo", "").strip()
    password = datos.get("password", "")

    if not nombre or not correo or not password:
        return {"mensaje": "Todos los campos son obligatorios"}, 400
 
    if len(password) < 8 or len(password) > 15:
       return {
        "mensaje": "La contraseña debe tener entre 8 y 15 caracteres"
    }, 400
    conec = conectar_bd()
    cursor = conec.cursor()

    try:
        # Verificar si el correo ya existe
        sql = "SELECT id FROM usuarios WHERE correo = %s"
        cursor.execute(sql, (correo,))

        usuario = cursor.fetchone()

        if usuario:
          return {"mensaje": "El correo ya está registrado"}, 409

        # Insertar el usuario
        sql = """
            INSERT INTO usuarios (nombre, correo, password,rol)
            VALUES (%s, %s, %s, %s)
        """

        password_hash = generate_password_hash(password)

        valores = (nombre, correo, password_hash, 'aprendiz')

        cursor.execute(sql, valores)
        conec.commit()

        id_generado = cursor.lastrowid

        return {
            "mensaje": "Usuario registrado correctamente",
            "id": id_generado
        }, 201

    except Exception as e:
        conec.rollback()
        print("Error al registrar usuario:", e)
        return {"mensaje": "Error al registrar el usuario"}, 500

    finally:
        cursor.close()
        conec.close()


# INICIAR SESIÓN
@app.route("/api/login", methods=["POST"])
def login():

    datos = request.get_json()

    if not datos:
        return jsonify({"mensaje": "Datos incompletos"}), 400

    correo = datos.get("correo", "").strip().lower()
    password = datos.get("password", "")

    if not correo or not password:
        return jsonify({"mensaje": "Correo y contraseña son obligatorios"}), 400

    conexion = conectar_bd()
    cursor = conexion.cursor(dictionary=True)

    try:
        sql = """
            SELECT id, nombre, correo, password, rol, estado
            FROM usuarios
            WHERE correo = %s
        """

        cursor.execute(sql, (correo,))
        usuario = cursor.fetchone()

        if not usuario:
            return jsonify({"mensaje": "Correo o contraseña incorrectos"}), 401

        if not usuario["estado"]:
            return jsonify({"mensaje": "La cuenta esta desactivada"}), 403

        if not check_password_hash(usuario["password"], password):
            return jsonify({"mensaje": "Correo o contraseña incorrectos"}), 401

        token = create_access_token(
            identity=str(usuario["id"]),
            additional_claims={"rol": usuario["rol"]}
        )

        return jsonify({
            "mensaje": "Inicio de sesión correcto",
            "token": token,
            "usuario": {
                "id": usuario["id"],
                "nombre": usuario["nombre"],
                "correo": usuario["correo"],
                "rol": usuario["rol"]
            }
        }), 200

    finally:
        cursor.close()
        conexion.close()



#listar

@app.route("/api/listarhv", methods=["GET"])
@jwt_required()
def listar_hojasvida():

    id_usuario = get_jwt_identity()
    rol = (get_jwt().get("rol") or "").lower()

    conexion = conectar_bd()
    cursor = conexion.cursor(dictionary=True)

    try:
        if rol == "reclutador":

            cursor.execute("SELECT * FROM hojas_vida")
            return jsonify(cursor.fetchall()), 200

        if rol == "aprendiz":

            cursor.execute("""
                SELECT *
                FROM hojas_vida
                WHERE id_usuario = %s
            """, (id_usuario,))

            hojas_vida = cursor.fetchone()

            if not hojas_vida:
                return jsonify({"Mensaje": "No tienes hoja de vida registrada"}), 404

            hv_id = hojas_vida["id"]

            cursor.execute(
                "SELECT * FROM estudios WHERE hoja_vida_id = %s",
                (hv_id,)
            )
            estudios = cursor.fetchall()

            cursor.execute(
                "SELECT * FROM cursos WHERE hoja_vida_id = %s",
                (hv_id,)
            )
            cursos = cursor.fetchall()

            cursor.execute(
                "SELECT * FROM experiencias WHERE hoja_vida_id = %s",
                (hv_id,)
            )
            experiencias = cursor.fetchall()

            # Cada experiencia lleva sus habilidades
            for exp in experiencias:
                cursor.execute(
                    "SELECT * FROM habilidades WHERE experiencia_id = %s",
                    (exp["id"],)
                )
                exp["habilidades"] = cursor.fetchall()

            return jsonify({
                "Datos_personales": hojas_vida,
                "Estudios": estudios,
                "Cursos": cursos,
                "Experiencias": experiencias
            }), 200

        return jsonify({"Mensaje": "Rol no autorizado"}), 403

    finally:
        cursor.close()
        conexion.close()



# REGISTRAR HOJA DE VIDA

@app.route('/api/registrohv', methods=['POST'])
@jwt_required()
def registrar_hoja_vida():

    conec = conectar_bd()
    cursor = conec.cursor()
    datos = request.get_json()

    print("DATOS RECIBIDOS:", datos)

    if not datos:
        cursor.close()
        conec.close()
        return {'mensaje': 'No se recibieron datos para el registro'}

    # Obtener ID del usuario desde el token
    id_usuario = get_jwt_identity()

    # Verificar si el usuario ya tiene una hoja de vida
    buscar_usuario = """
        SELECT id FROM hojas_vida
        WHERE id_usuario = %s
    """

    cursor.execute(buscar_usuario, (id_usuario,))
    usuario = cursor.fetchone()

    if usuario:
        cursor.close()
        conec.close()
        return {'mensaje': "Este usuario ya tiene una hoja de vida"}

    # Verificar si el correo ya está registrado
    buscar = "SELECT id, nombre FROM hojas_vida WHERE correo = %s"
    cursor.execute(buscar, (datos['correo'],))

    resultado = cursor.fetchone()

    if resultado:
        cursor.close()
        conec.close()
        return {'mensaje': "El correo ya se encuentra registrado"}

    sql = """
        INSERT INTO hojas_vida
        (
            id_usuario, nombre, edad, ciudad, correo,
            foto, programa, ficha, jornada
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    cursor.execute(
        sql,
        (
            id_usuario,
            datos['nombre'],
            datos['edad'],
            datos['ciudad'],
            datos['correo'],
            datos.get('foto'),
            datos['programa'],
            datos['ficha'],
            datos['jornada']
        )
    )

    id_generado = cursor.lastrowid

    conec.commit()
    cursor.close()
    conec.close()

    return {
        'mensaje': "Registro hoja de vida",
        'id': id_generado
    }


@app.route('/')
def inicio():
    return 'Api hoja de vida funcionando'



# Consultar todas las hojas de vida completas (solo reclutador)
@app.route("/api/hojas-vida", methods=['GET'])
@rol_requerido('reclutador')
def obtener_hojasvida():

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    try:

        # Consultar todas las hojas de vida
        cursor.execute("SELECT * FROM hojas_vida")
        hojas_vida = cursor.fetchall()

        # Guardar las hojas de vida organizadas
        hojas_completas = []

        # Recorrer cada hoja de vida
        for hoja in hojas_vida:

            id_hoja = hoja["id"]

            # Consultar estudios
            cursor.execute(
                "SELECT * FROM estudios WHERE hoja_vida_id = %s",
                (id_hoja,)
            )
            estudios = cursor.fetchall()

            # Consultar cursos
            cursor.execute(
                "SELECT * FROM cursos WHERE hoja_vida_id = %s",
                (id_hoja,)
            )
            cursos = cursor.fetchall()

            # Consultar experiencias
            cursor.execute(
                "SELECT * FROM experiencias WHERE hoja_vida_id = %s",
                (id_hoja,)
            )
            experiencias = cursor.fetchall()

            # Consultar habilidades de cada experiencia
            for experiencia in experiencias:

                cursor.execute(
                    """
                    SELECT * FROM habilidades
                    WHERE experiencia_id = %s
                    """,
                    (experiencia["id"],)
                )

                experiencia["habilidades"] = cursor.fetchall()

            # Organizar la información por secciones
            hojas_completas.append({
                "datos_personales": hoja,
                "estudios": estudios,
                "cursos": cursos,
                "experiencias": experiencias
            })

        return jsonify(hojas_completas), 200

    except Exception as e:

        print("Error al consultar hojas de vida:", e)

        return jsonify({
            "mensaje": "Error al consultar las hojas de vida"
        })

    finally:

        cursor.close()
        connec.close()


# CONSULTAR HOJA DE VIDA POR CORREO
@app.route("/api/consultarhv/<string:correo>", methods=['GET'])
@jwt_required()
def obtener_hvida(correo):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM hojas_vida WHERE correo = %s"
    cursor.execute(sql, (correo,))

    datos = cursor.fetchone()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro la hoja de vida"}, 404

    return datos


# ACTUALIZAR HOJA DE VIDA
@app.route("/api/actualizarhv/<int:id>", methods=["PUT"])
@jwt_required()
def actualizar_hvida(id):

    datos = request.get_json()
    connec = conectar_bd()
    cursor = connec.cursor(buffered=True)

    cursor.execute("SELECT id FROM hojas_vida WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro la hoja de vida"}

    sqlcorreo = """
        SELECT id FROM hojas_vida
        WHERE correo = %s AND id = %s
    """

    cursor.execute(sqlcorreo, (datos["correo"], id))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "El correo ya se encuentra registrado en otra hoja de vida"}

    sql = """
        UPDATE hojas_vida
        SET nombre = %s,
            edad = %s,
            ciudad = %s,
            correo = %s,
            foto = %s,
            programa = %s,
            ficha = %s,
            jornada = %s
        WHERE id = %s
    """

    valor = (
        datos['nombre'],
        datos['edad'],
        datos['ciudad'],
        datos['correo'],
        datos['foto'],
        datos['programa'],
        datos['ficha'],
        datos['jornada'],
        id
    )

    cursor.execute(sql, valor)
    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Hoja de vida actualizada", "id": id}


# ELIMINAR HOJA DE VIDA
@app.route("/api/eliminarhv/<int:id>", methods=["DELETE"])
@jwt_required()
def eliminar_hvida(id):
    
    id_usuario = get_jwt_identity()
    rol = get_jwt().get("rol")
    
    if rol == "reclutador":
        return {"mensaje": "No tiene permiso para eliminar hojas de vida"}, 403
    
    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)
    
    try:
    
        cursor.execute("SELECT id FROM hojas_vida WHERE id = %s and id_usuario = %s", (id, id_usuario))
        
        existe = cursor.fetchone()
        
        if existe is None:
             cursor.close()
             connec.close()
             
             return jsonify({"mensaje": "No se encontro la hoja de vida"}), 404
        
        sql = """DELETE FROM hojas_vida WHERE id = %s and id_usuario = %s"""
        cursor.execute(sql, (id, id_usuario))
        connec.commit()
        
        return {"mensaje": "Hoja de vida eliminada"}
    
    except Exception as e:
        print("Error al eliminar hoja de vida:", e)
        return {"mensaje": "Error al eliminar la hoja de vida"}, 500
    
    finally:
        cursor.close()
        connec.close()


# CONSULTAR ESTUDIOS
@app.route("/api/consultarestudios/<int:id>", methods=['GET'])
@jwt_required()
def consultar_estudios(id):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM estudios WHERE hoja_vida_id = %s"
    cursor.execute(sql, (id,))

    datos = cursor.fetchall()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro el estudio"}

    return datos



# REGISTRAR ESTUDIO
@app.route('/api/registroestudio/<int:id>', methods=['POST'])
@jwt_required()
def registrar_estudio(id):

    conec = conectar_bd()
    cursor = conec.cursor()
    datos = request.get_json()

    sql = """
        INSERT INTO estudios
        (
            hoja_vida_id,
            nivel_formacion,
            institucion,
            titulo_obtenido,
            anio_graduacion
        )
        VALUES (%s, %s, %s, %s, %s)
    """

    cursor.execute(
        sql,
        (
            id,
            datos['nivel_formacion'],
            datos['institucion'],
            datos['titulo_obtenido'],
            datos['anio_graduacion']
        )
    )

    id_generado = cursor.lastrowid

    conec.commit()
    cursor.close()
    conec.close()

    return {'mensaje': "Registro estudio exitoso", 'id': id_generado}


# CONSULTAR UN ESTUDIO
@app.route("/api/consultar_estudio/<int:id>", methods=['GET'])
@jwt_required()
def consultar_estudio(id):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM estudios WHERE id = %s"
    cursor.execute(sql, (id,))

    datos = cursor.fetchone()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro el estudio"}

    return datos


# ACTUALIZAR ESTUDIO
@app.route("/api/actualizar_estudio/<int:id>", methods=["PUT"])
@jwt_required()
def actualizar_estudio(id):

    datos = request.get_json()
    connec = conectar_bd()
    cursor = connec.cursor(buffered=True)

    cursor.execute("SELECT id FROM estudios WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro el estudio"}

    sql = """
        UPDATE estudios
        SET nivel_formacion = %s,
            institucion = %s,
            titulo_obtenido = %s,
            anio_graduacion = %s
        WHERE id = %s
    """

    valor = (
        datos['nivel_formacion'],
        datos['institucion'],
        datos['titulo_obtenido'],
        datos['anio_graduacion'],
        id
    )

    cursor.execute(sql, valor)
    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Hoja de vida actualizada", "id": id}



# ELIMINAR ESTUDIO
@app.route("/api/eliminar_estudio/<int:id>", methods=["DELETE"])
@jwt_required()
def eliminar_estudio(id):

    connec = conectar_bd()
    cursor = connec.cursor()

    cursor.execute("SELECT id FROM estudios WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro el estudio"}

    sql = "DELETE FROM estudios WHERE id = %s"
    cursor.execute(sql, (id,))

    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Estudio eliminado"}



# CONSULTAR EXPERIENCIAS
@app.route("/api/consultarexperiencias/<int:id>", methods=['GET'])
@jwt_required()
def consultar_experiencias(id):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM experiencias WHERE hoja_vida_id = %s"
    cursor.execute(sql, (id,))

    datos = cursor.fetchall()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro la experiencia"}

    return datos



# REGISTRAR EXPERIENCIA
@app.route('/api/registroexperiencia/<int:id>', methods=['POST'])
@jwt_required()
def registrar_experiencia(id):

    conec = conectar_bd()
    cursor = conec.cursor()
    datos = request.get_json()

    sql = """
        INSERT INTO experiencias
        (hoja_vida_id, empresa, cargo, tiempo_experiencia, funciones)
        VALUES (%s, %s, %s, %s, %s)
    """

    cursor.execute(
        sql,
        (
            id,
            datos['empresa'],
            datos['cargo'],
            datos['tiempo_experiencia'],
            datos['funciones']
        )
    )

    id_generado = cursor.lastrowid

    conec.commit()
    cursor.close()
    conec.close()

    return {'mensaje': "Registro experiencia exitoso", 'id': id_generado}



# CONSULTAR UNA EXPERIENCIA
@app.route("/api/consultar_experiencia/<int:id>", methods=['GET'])
@jwt_required()
def consultar_experiencia(id):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM experiencias WHERE id = %s"
    cursor.execute(sql, (id,))

    datos = cursor.fetchone()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro la experiencia"}

    return datos



# ACTUALIZAR EXPERIENCIA
@app.route("/api/actualizar_experiencia/<int:id>", methods=["PUT"])
@jwt_required()
def actualizar_experiencia(id):

    datos = request.get_json()
    connec = conectar_bd()
    cursor = connec.cursor(buffered=True)

    cursor.execute("SELECT id FROM experiencias WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro la experiencia"}

    sql = """
        UPDATE experiencias
        SET empresa = %s,
            cargo = %s,
            tiempo_experiencia = %s,
            funciones = %s
        WHERE id = %s
    """

    valor = (
        datos['empresa'],
        datos['cargo'],
        datos['tiempo_experiencia'],
        datos['funciones'],
        id
    )

    cursor.execute(sql, valor)
    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Hoja de vida actualizada", "id": id}


# ELIMINAR EXPERIENCIA
@app.route("/api/eliminar_experiencia/<int:id>", methods=["DELETE"])
@jwt_required()
def eliminar_experiencia(id):

    connec = conectar_bd()
    cursor = connec.cursor()

    cursor.execute("SELECT id FROM experiencias WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro la experiencia"}

    sql = "DELETE FROM experiencias WHERE id = %s"
    cursor.execute(sql, (id,))

    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Experiencia eliminada"}


# CONSULTAR HABILIDADES
@app.route("/api/consultarhabilidades/<int:id>", methods=['GET'])
@jwt_required()
def consultar_habilidades(id):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM habilidades WHERE experiencia_id = %s"
    cursor.execute(sql, (id,))

    datos = cursor.fetchall()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro la habilidad"}

    return datos


# REGISTRAR HABILIDAD
@app.route('/api/registrohabilidades/<int:id>', methods=['POST'])
@jwt_required()
def registrar_habilidad(id):

    conec = conectar_bd()
    cursor = conec.cursor()
    datos = request.get_json()

    sql = """
        INSERT INTO habilidades (experiencia_id, nombre)
        VALUES (%s, %s)
    """

    cursor.execute(
        sql,
        (
            id,
            datos['nombre']
        )
    )

    id_generado = cursor.lastrowid

    conec.commit()
    cursor.close()
    conec.close()

    return {'mensaje': "Registro habilidad exitoso", 'id': id_generado}


# ==========================================
# CONSULTAR UNA HABILIDAD
# ==========================================

@app.route("/api/consultar_habilidad/<int:id>", methods=['GET'])
@jwt_required()
def consultar_habilidad(id):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM habilidades WHERE id = %s"
    cursor.execute(sql, (id,))

    datos = cursor.fetchone()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro la habilidad"}

    return datos


# ACTUALIZAR HABILIDAD
@app.route("/api/actualizar_habilidad/<int:id>", methods=["PUT"])
@jwt_required()
def actualizar_habilidad(id):

    datos = request.get_json()
    connec = conectar_bd()
    cursor = connec.cursor(buffered=True)

    cursor.execute("SELECT id FROM habilidades WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro la habilidad"}

    sql = "UPDATE habilidades SET nombre = %s WHERE id = %s"

    valor = (
        datos['nombre'],
        id
    )

    cursor.execute(sql, valor)
    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Habilidad actualizada", "id": id}



# ELIMINAR HABILIDAD
@app.route("/api/eliminar_habilidad/<int:id>", methods=["DELETE"])
@jwt_required()
def eliminar_habilidad(id):

    connec = conectar_bd()
    cursor = connec.cursor()

    cursor.execute("SELECT id FROM habilidades WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro la habilidad"}

    sql = "DELETE FROM habilidades WHERE id = %s"
    cursor.execute(sql, (id,))

    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Habilidad eliminada"}


# CONSULTAR CURSOS
@app.route("/api/consultarcursos/<int:id>", methods=['GET'])
@jwt_required()
def consultar_cursos(id):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM cursos WHERE hoja_vida_id = %s"
    cursor.execute(sql, (id,))

    datos = cursor.fetchall()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro el curso"}

    return datos


# REGISTRAR CURSO
@app.route('/api/registrocursos/<int:id>', methods=['POST'])
@jwt_required()
def registrar_curso(id):

    conec = conectar_bd()
    cursor = conec.cursor()
    datos = request.get_json()

    sql = """
        INSERT INTO cursos (hoja_vida_id, nombre_curso)
        VALUES (%s, %s)
    """

    cursor.execute(
        sql,
        (
            id,
            datos['nombre_curso']
        )
    )

    id_generado = cursor.lastrowid

    conec.commit()
    cursor.close()
    conec.close()

    return {'mensaje': "Registro curso exitoso", 'id': id_generado}



# CONSULTAR UN CURSO
@app.route("/api/consultar_curso/<int:id>", methods=['GET'])
@jwt_required()
def consultar_curso(id):

    connec = conectar_bd()
    cursor = connec.cursor(dictionary=True)

    sql = "SELECT * FROM cursos WHERE id = %s"
    cursor.execute(sql, (id,))

    datos = cursor.fetchone()

    cursor.close()
    connec.close()

    if datos is None:
        return {"mensaje": "No se encontro el curso"}

    return datos


# ACTUALIZAR CURSO
@app.route("/api/actualizar_curso/<int:id>", methods=["PUT"])
@jwt_required()
def actualizar_curso(id):

    datos = request.get_json()
    connec = conectar_bd()
    cursor = connec.cursor(buffered=True)

    cursor.execute("SELECT id FROM cursos WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro el curso"}

    sql = """
        UPDATE cursos
        SET nombre_curso = %s
        WHERE id = %s
    """

    valor = (
        datos['nombre_curso'],
        id
    )

    cursor.execute(sql, valor)
    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Curso actualizado", "id": id}



# ELIMINAR CURSO
@app.route("/api/eliminar_curso/<int:id>", methods=["DELETE"])
@jwt_required()
def eliminar_curso(id):

    connec = conectar_bd()
    cursor = connec.cursor()

    cursor.execute("SELECT id FROM cursos WHERE id = %s", (id,))
    result = cursor.fetchone()

    if result is None:
        cursor.close()
        connec.close()
        return {"mensaje": "No se encontro el curso"}

    sql = "DELETE FROM cursos WHERE id = %s"
    cursor.execute(sql, (id,))

    connec.commit()
    cursor.close()
    connec.close()

    return {"mensaje": "Curso eliminado"}


if __name__ == '__main__':
    app.run(debug=True)
