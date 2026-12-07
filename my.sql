
CREATE DATABASE hoja_vida;

USE hoja_vida; 


CREATE TABLE hojas_vida (
    id INT AUTO_INCREMENT PRIMARY KEY,
    id_usuario INT NOT NULL UNIQUE,
    foto VARCHAR(255),
    nombre VARCHAR(100) NOT NULL,
    edad INT NOT NULL,
    ciudad VARCHAR(100) NOT NULL,
    correo VARCHAR(150) NOT NULL UNIQUE,
    programa VARCHAR(100) NOT NULL,
    ficha VARCHAR(30) NOT NULL,
    jornada VARCHAR(50) NOT NULL,

    FOREIGN KEY (id_usuario)
    REFERENCES usuarios(id)
);

CREATE TABLE estudios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    hoja_vida_id INT NOT NULL,
    nivel_formacion VARCHAR(100) NOT NULL,
    titulo_obtenido VARCHAR(150) NOT NULL,
    institucion VARCHAR(150) NOT NULL,
    anio_graduacion YEAR NOT NULL,

    FOREIGN KEY (hoja_vida_id)
    REFERENCES hojas_vida(id)
    ON DELETE CASCADE
);

CREATE TABLE cursos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    hoja_vida_id INT NOT NULL,
    nombre_curso VARCHAR(150) NOT NULL,

    FOREIGN KEY (hoja_vida_id)
    REFERENCES hojas_vida(id)
    ON DELETE CASCADE
);

CREATE TABLE experiencias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    hoja_vida_id INT NOT NULL,
    empresa VARCHAR(150),
    cargo VARCHAR(100),
    tiempo_experiencia VARCHAR(100),
    funciones TEXT,
    habilidades_tecnicas TEXT,

    FOREIGN KEY (hoja_vida_id)
    REFERENCES hojas_vida(id)
    ON DELETE CASCADE
);

CREATE TABLE habilidades (
    id INT AUTO_INCREMENT PRIMARY KEY,
    experiencia_id INT NOT NULL,
    nombre VARCHAR(150) NOT NULL,

    FOREIGN KEY (experiencia_id)
    REFERENCES experiencias(id)
    ON DELETE CASCADE
);

CREATE TABLE usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    correo VARCHAR(150) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    rol ENUM('aprendiz', 'reclutador') NOT NULL DEFAULT 'aprendiz',
    estado TINYINT(1) NOT NULL DEFAULT 1,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

DESCRIBE hojas_vida;
SELECT id, nombre, correo, rol
FROM usuarios
WHERE rol = 'aprendiz';

SELECT id, nombre, correo
FROM hojas_vida;


