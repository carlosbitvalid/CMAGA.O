from flask import Flask, render_template, request, redirect
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from flask import send_file
from flask import jsonify
import io
import sqlite3

app = Flask(__name__)

# Crear base de datos si no existe
def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    #TABLA DE OBRAS INICIO#
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS obras (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT,
        ubicacion TEXT,
        fecha TEXT,
        entidad TEXT
        )
    ''')
    #TABLA DE NUEVOS ASIENTOS#
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS asientos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        obra_id INTEGER,
        fecha TEXT,
        numero INTEGER,
        avance TEXT,
        observaciones TEXT,
        FOREIGN KEY (obra_id) REFERENCES obras(id)
        
        
    )
    ''')
    #TABLA DE MATERIALES#
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS materiales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        obra_id INTEGER,
        nombre TEXT,
        stock REAL DEFAULT 0
    )
    ''')
    #TABLA DE MOVIMIENTOS#
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS movimientos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        material_id INTEGER,
        asiento_id INTEGER,
        tipo TEXT,
        cantidad REAL
    )
    ''')
    #TABLA DE DE METRADOS#
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS metrados (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        asiento_id INTEGER,
        partida TEXT,
        descripcion TEXT,
        unidad TEXT,
        cantidad REAL
    )
    ''')
    
    conn.commit()
    conn.close()

init_db()

# Página principal
@app.route("/")
def index():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM obras")
    obras = cursor.fetchall()
    
    conn.close()
    
    return render_template("index.html", obras=obras)

# Crear obra
@app.route("/crear", methods=["POST"])
def crear():
    nombre = request.form["nombre"]
    entidad = request.form["entidad"]
    ubicacion = request.form["ubicacion"]
    fecha = request.form["fecha"]
    
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    cursor.execute("INSERT INTO obras (nombre, entidad, ubicacion, fecha) VALUES (?, ?, ?, ?)",
                   (nombre, entidad, ubicacion, fecha))
    
    conn.commit()
    conn.close()
    
    return redirect("/")
#AL GUARDAR LAS OBRAS#
@app.route("/obra/<int:id>")
def ver_obra(id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM obras WHERE id = ?", (id,))
    obra = cursor.fetchone()
    
    cursor.execute("SELECT * FROM asientos WHERE obra_id = ?", (id,))
    asientos = cursor.fetchall()
    
    conn.close()
    
    return render_template("obra.html", obra=obra, asientos=asientos)

#SECCION DE OBRAS#
@app.route("/nuevo_asiento/<int:obra_id>")
def nuevo_asiento(obra_id):
    return render_template("nuevo_asiento.html", obra_id=obra_id)
#GUARDAR ASIENTOS#
@app.route("/guardar_asiento", methods=["POST"])
def guardar_asiento():
    obra_id = request.form["obra_id"]
    fecha = request.form["fecha"]
    avance = request.form["avance"]
    observaciones = request.form.get("observaciones")

    materiales = request.form.getlist("material[]")
    tipos = request.form.getlist("tipo[]")
    cantidades = request.form.getlist("cantidad[]")

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # Número correlativo
    cursor.execute("SELECT COUNT(*) FROM asientos WHERE obra_id = ?", (obra_id,))
    numero = cursor.fetchone()[0] + 1

    # Crear asiento
    cursor.execute("""
        INSERT INTO asientos (obra_id, fecha, numero, avance, observaciones)
        VALUES (?, ?, ?, ?, ?)
    """, (obra_id, fecha, numero, avance, observaciones))

    asiento_id = cursor.lastrowid
    # --- MATERIALES MÚLTIPLES ---
    for i in range(len(materiales)):
        material_nombre = materiales[i]
        tipo = tipos[i]
        cantidad = cantidades[i]

        if material_nombre and cantidad:
            cursor.execute("""
                SELECT id, stock FROM materiales
                WHERE nombre = ? AND obra_id = ?
            """, (material_nombre, obra_id))

            material = cursor.fetchone()

            if material:
                material_id = material[0]
                stock_actual = material[1]
            else:
                cursor.execute("""
                    INSERT INTO materiales (obra_id, nombre, stock)
                    VALUES (?, ?, 0)
                """, (obra_id, material_nombre))

                material_id = cursor.lastrowid
                stock_actual = 0

            cantidad = float(cantidad)

            if tipo == "ingreso":
                nuevo_stock = stock_actual + cantidad
            else:
                if cantidad > stock_actual:
                    conn.close()
                    return "Error: stock insuficiente"
    
                nuevo_stock = stock_actual - cantidad
            cursor.execute("""
                UPDATE materiales SET stock = ?
                WHERE id = ?
            """, (nuevo_stock, material_id))

            cursor.execute("""
                INSERT INTO movimientos (material_id, asiento_id, tipo, cantidad)
                VALUES (?, ?, ?, ?)
            """, (material_id, asiento_id, tipo, cantidad))   
    

    # --- MATERIALES ---
    if material_nombre and cantidad:
        # Buscar material
        cursor.execute("""
            SELECT id, stock FROM materiales
            WHERE nombre = ? AND obra_id = ?
        """, (material_nombre, obra_id))

        material = cursor.fetchone()

        if material:
            material_id = material[0]
            stock_actual = material[1]
        else:
            # Crear nuevo material
            cursor.execute("""
                INSERT INTO materiales (obra_id, nombre, stock)
                VALUES (?, ?, 0)
            """, (obra_id, material_nombre))

            material_id = cursor.lastrowid
            stock_actual = 0

        cantidad = float(cantidad)

        # Actualizar stock
        if tipo == "ingreso":
            nuevo_stock = stock_actual + cantidad
        else:
            nuevo_stock = stock_actual - cantidad

        cursor.execute("""
            UPDATE materiales SET stock = ?
            WHERE id = ?
        """, (nuevo_stock, material_id))

        # Registrar movimiento
        cursor.execute("""
            INSERT INTO movimientos (material_id, asiento_id, tipo, cantidad)
            VALUES (?, ?, ?, ?)
        """, (material_id, asiento_id, tipo, cantidad))
        
        # --- METRADOS ---
    partida = request.form.get("partida")
    descripcion = request.form.get("descripcion")
    unidad = request.form.get("unidad")
    cantidad_metrado = request.form.get("cantidad_metrado")

    if partida and cantidad_metrado:
        cursor.execute("""
            INSERT INTO metrados (asiento_id, partida, descripcion, unidad, cantidad)
            VALUES (?, ?, ?, ?, ?)
        """, (asiento_id, partida, descripcion, unidad, cantidad_metrado))

    conn.commit()
    conn.close()

    return redirect(f"/obra/{obra_id}")

#ruta materiales#
@app.route("/obra/<int:id>/materiales")
def ver_materiales(id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT nombre, stock 
        FROM materiales 
        WHERE obra_id = ?
    """, (id,))
    
    materiales = cursor.fetchall()
    
    conn.close()
    
    return render_template("materiales.html", materiales=materiales, obra_id=id)
@app.route("/asiento/<int:id>")
def ver_asiento(id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # Asiento
    cursor.execute("SELECT * FROM asientos WHERE id = ?", (id,))
    asiento = cursor.fetchone()

    # Obra
    cursor.execute("SELECT * FROM obras WHERE id = ?", (asiento[1],))
    obra = cursor.fetchone()

    # Materiales usados en ese asiento
    cursor.execute("""
        SELECT m.nombre, mov.tipo, mov.cantidad
        FROM movimientos mov
        JOIN materiales m ON mov.material_id = m.id
        WHERE mov.asiento_id = ?
    """, (id,))
    
    materiales = cursor.fetchall()
    #mostrar metrados en vista#
    cursor.execute("""
    SELECT partida, descripcion, unidad, cantidad
    FROM metrados
    WHERE asiento_id = ?
    """, (id,))

    metrados = cursor.fetchall()

    conn.close()

    return render_template("asiento.html", asiento=asiento, obra=obra, materiales=materiales, metrados=metrados)

#FUNCION PDF#
@app.route("/asiento/<int:id>/pdf")
def generar_pdf(id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM asientos WHERE id = ?", (id,))
    asiento = cursor.fetchone()

    cursor.execute("SELECT * FROM obras WHERE id = ?", (asiento[1],))
    obra = cursor.fetchone()

    cursor.execute("""
        SELECT m.nombre, mov.tipo, mov.cantidad
        FROM movimientos mov
        JOIN materiales m ON mov.material_id = m.id
        WHERE mov.asiento_id = ?
    """, (id,))
    materiales = cursor.fetchall()

    conn.close()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer)

    styles = getSampleStyleSheet()
    elements = []

    # ===== TÍTULO =====
    elements.append(Paragraph("CUADERNO DE OBRA", styles["Title"]))
    elements.append(Spacer(1, 10))

    # ===== DATOS GENERALES (TABLA) =====
    datos = [
        ["Obra", obra[1]],
        ["Entidad Ejecutora", obra[4]],
        ["Ubicación", obra[2]],
        ["Fecha", asiento[2]],
        ["Asiento N°", str(asiento[3])]
    ]

    tabla_datos = Table(datos, colWidths=[120, 300])
    tabla_datos.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (0,-1), colors.lightgrey),
    ]))

    elements.append(tabla_datos)
    elements.append(Spacer(1, 15))

        # ===== MATERIALES =====
    elements.append(Paragraph("2. CONTROL DE MATERIALES", styles["Heading2"]))

    data = [["Material", "Tipo", "Cantidad"]]
    for m in materiales:
        data.append([m[0], m[1], str(m[2])])

    tabla_materiales = Table(data, colWidths=[200, 100, 100])
    tabla_materiales.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('ALIGN', (1,1), (-1,-1), 'CENTER')
    ]))

    elements.append(tabla_materiales)
    elements.append(Spacer(1, 20))
    
    # ===== AVANCE =====
    elements.append(Paragraph("1. AVANCE DE OBRA", styles["Heading2"]))
    avance_lista = asiento[4].split("\n")
    avance_texto = "<br/>".join([f"• {a}" for a in avance_lista if a.strip()])

    elements.append(Paragraph("1. AVANCE DE OBRA", styles["Heading2"]))
    elements.append(Paragraph(avance_texto, styles["Normal"]))
    elements.append(Spacer(1, 15))


        # ===== METRADOS =====
    elements.append(Paragraph("3. METRADOS", styles["Heading2"]))

    cursor = sqlite3.connect('database.db').cursor()
    cursor.execute("""
        SELECT partida, descripcion, unidad, cantidad
        FROM metrados
        WHERE asiento_id = ?
    """, (id,))
    metrados_pdf = cursor.fetchall()

    data_metrados = [["Partida", "Descripción", "Unidad", "Cantidad"]]

    for m in metrados_pdf:
        data_metrados.append([m[0], m[1], m[2], str(m[3])])

    tabla_metrados = Table(data_metrados, colWidths=[80, 180, 80, 80])
    tabla_metrados.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (-1,0), colors.grey)
    ]))

    elements.append(tabla_metrados)
    elements.append(Spacer(1, 20))
      

    # ===== OBSERVACIONES (vacío por ahora) =====
    # ===== OBSERVACIONES =====
    elements.append(Paragraph("4. OBSERVACIONES", styles["Heading2"]))

    obs_lista = asiento[5].split("\n") if asiento[5] else []
    obs_texto = "<br/>".join([f"• {o}" for o in obs_lista if o.strip()])

    elements.append(Paragraph("4. OBSERVACIONES", styles["Heading2"]))
    elements.append(Paragraph(obs_texto, styles["Normal"]))
    elements.append(Spacer(1, 20))

    # ===== FIRMAS =====
    firmas = [
        ["____________________", "____________________"],
        ["Residente de Obra", "Supervisor"]
    ]

    tabla_firmas = Table(firmas, colWidths=[200, 200])
    tabla_firmas.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER')
    ]))

    elements.append(tabla_firmas)

    # ===== GENERAR PDF =====
    doc.build(elements)

    buffer.seek(0)

    return send_file(buffer, as_attachment=True,
                     download_name=f"asiento_{asiento[3]}.pdf",
                     mimetype='application/pdf')

#RUTA INTELIGENTE DE OBRA ID#
@app.route("/materiales/<int:obra_id>")
def obtener_materiales(obra_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("""
        SELECT nombre FROM materiales
        WHERE obra_id = ?
    """, (obra_id,))

    materiales = [row[0] for row in cursor.fetchall()]

    conn.close()

    return jsonify(materiales)

if __name__ == "__main__":
    app.run()