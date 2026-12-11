import os
from flask import Flask, render_template, request, redirect, url_for, flash
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import date

app = Flask(__name__)
app.secret_key = 'minimarket_peru_secret'

DB_CONFIG = {
    "host": "localhost",
    "port": "5432",
    "database": "BDMinimarket",
    "user": "postgres",
    "password": "1234"
}

def get_db_connection():
    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        return psycopg2.connect(database_url, cursor_factory=RealDictCursor)
    return psycopg2.connect(**DB_CONFIG, cursor_factory=RealDictCursor)

def obtener_siguiente_id(cur, tabla, columna):
    cur.execute(f"SELECT COALESCE(MAX({columna}), 0) + 1 AS siguiente FROM {tabla};")
    return cur.fetchone()['siguiente']

@app.route('/')
def catalogo():
    conn = get_db_connection()
    cur = conn.cursor()
    categoria_filtro = request.args.get('categoria', '')

    cur.execute("SELECT DISTINCT descripcion FROM catalogo WHERE descripcion IS NOT NULL ORDER BY descripcion;")
    categorias = [row['descripcion'] for row in cur.fetchall()]

    if categoria_filtro:
        cur.execute("""
            SELECT c.codigo_categoria, c.nombre_del_producto AS nombre_catalogo, 
                   c.precio AS precio_catalogo, c.cantidad, c.descripcion,
                   p.codigo_producto, p.cantidad_stock
            FROM catalogo c
            LEFT JOIN producto p ON c.codigo_producto = p.codigo_producto
            WHERE c.descripcion = %s
            ORDER BY c.codigo_categoria ASC;
        """, (categoria_filtro,))
    else:
        cur.execute("""
            SELECT c.codigo_categoria, c.nombre_del_producto AS nombre_catalogo, 
                   c.precio AS precio_catalogo, c.cantidad, c.descripcion,
                   p.codigo_producto, p.cantidad_stock
            FROM catalogo c
            LEFT JOIN producto p ON c.codigo_producto = p.codigo_producto
            ORDER BY c.codigo_categoria ASC;
        """)
    items_catalogo = cur.fetchall()
    
    cur.execute("SELECT * FROM producto ORDER BY codigo_producto ASC;")
    productos = cur.fetchall()
    
    cur.close()
    conn.close()
    return render_template('catalogo.html', items=items_catalogo, productos=productos, 
                           categorias=categorias, categoria_actual=categoria_filtro)

@app.route('/agregar-catalogo', methods=['POST'])
def agregar_catalogo():
    conn = get_db_connection()
    cur = conn.cursor()
    nuevo_id = obtener_siguiente_id(cur, "catalogo", "codigo_categoria")
    cur.execute("""
        INSERT INTO catalogo (codigo_categoria, nombre_del_producto, precio, cantidad, descripcion, codigo_producto)
        VALUES (%s, %s, %s, %s, %s, %s);
    """, (nuevo_id, request.form['nombre'], request.form['precio'], 
          request.form['cantidad'], request.form['descripcion'], request.form['codigo_producto']))
    conn.commit()
    cur.close()
    conn.close()
    flash('Ítem agregado al catálogo correctamente.')
    return redirect(url_for('catalogo'))

@app.route('/productos', methods=['GET', 'POST'])
def productos():
    conn = get_db_connection()
    cur = conn.cursor()
    if request.method == 'POST':
        nuevo_id = obtener_siguiente_id(cur, "producto", "codigo_producto")
        cur.execute("""
            INSERT INTO producto (codigo_producto, nombre_del_producto, precio, cantidad_stock)
            VALUES (%s, %s, %s, %s);
        """, (nuevo_id, request.form['nombre'], request.form['precio'], request.form['stock']))
        conn.commit()
        flash(f'Producto registrado con código #{nuevo_id}.')
        return redirect(url_for('productos'))
        
    cur.execute("SELECT * FROM producto ORDER BY codigo_producto ASC;")
    lista_productos = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('productos.html', productos=lista_productos)

@app.route('/clientes', methods=['GET', 'POST'])
def clientes():
    conn = get_db_connection()
    cur = conn.cursor()
    if request.method == 'POST':
        nuevo_id = obtener_siguiente_id(cur, "cliente", "codigo_cliente")
        try:
            cur.execute("""
                INSERT INTO cliente (codigo_cliente, codigo_distrito, nombre, apellidos, dni, direccion, ruc, telefono, email)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
            """, (nuevo_id, request.form.get('codigo_distrito') or None, request.form['nombre'], 
                  request.form['apellidos'], request.form['dni'], request.form['direccion'], 
                  request.form['ruc'], request.form['telefono'], request.form['email']))
            conn.commit()
            flash('Cliente registrado con éxito.')
        except Exception as e:
            conn.rollback()
            flash(f'Error al registrar cliente: {e}')
        return redirect(url_for('clientes'))

    cur.execute("""
        SELECT c.*, d.nombre_distrito, p.nombre_provincia, dep.nombre_departamento
        FROM cliente c
        LEFT JOIN distrito d ON c.codigo_distrito = d.codigo_distrito
        LEFT JOIN provincia p ON d.codigo_provincia = p.codigo_provincia
        LEFT JOIN departamento dep ON p.codigo_departamento = dep.codigo_departamento
        ORDER BY c.codigo_cliente ASC;
    """)
    lista_clientes = cur.fetchall()
    
    cur.execute("""
        SELECT d.codigo_distrito, d.nombre_distrito, p.nombre_provincia, dep.nombre_departamento
        FROM distrito d
        JOIN provincia p ON d.codigo_provincia = p.codigo_provincia
        JOIN departamento dep ON p.codigo_departamento = dep.codigo_departamento
        ORDER BY d.codigo_distrito;
    """)
    distritos = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('clientes.html', clientes=lista_clientes, distritos=distritos)

@app.route('/nueva-venta', methods=['GET', 'POST'])
def nueva_venta():
    conn = get_db_connection()
    cur = conn.cursor()
    if request.method == 'POST':
        try:
            hoy = date.today()
            anio_str = str(hoy.year)
            meses_es = ["", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
                        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
            nombre_mes_actual = meses_es[hoy.month]

            cur.execute("SELECT codigo_año FROM año WHERE descripcion_año = %s;", (anio_str,))
            fila_anio = cur.fetchone()
            if fila_anio:
                cod_anio = fila_anio['codigo_año']
            else:
                cod_anio = obtener_siguiente_id(cur, "año", "codigo_año")
                cur.execute("INSERT INTO año (codigo_año, descripcion_año) VALUES (%s, %s);", (cod_anio, anio_str))

            cur.execute("SELECT codigo_mes FROM mes WHERE nombre_mes = %s AND codigo_año = %s;", (nombre_mes_actual, cod_anio))
            fila_mes = cur.fetchone()
            if fila_mes:
                cod_mes = fila_mes['codigo_mes']
            else:
                cod_mes = obtener_siguiente_id(cur, "mes", "codigo_mes")
                cur.execute("INSERT INTO mes (codigo_mes, nombre_mes, codigo_año) VALUES (%s, %s, %s);",
                            (cod_mes, nombre_mes_actual, cod_anio))

            cur.execute("SELECT codigo_dia FROM dia WHERE numero_dia = %s AND codigo_mes = %s AND codigo_año = %s;",
                        (hoy.day, cod_mes, cod_anio))
            fila_dia = cur.fetchone()
            if fila_dia:
                cod_dia = fila_dia['codigo_dia']
            else:
                cod_dia = obtener_siguiente_id(cur, "dia", "codigo_dia")
                cur.execute("INSERT INTO dia (codigo_dia, numero_dia, codigo_mes, codigo_año) VALUES (%s, %s, %s, %s);",
                            (cod_dia, hoy.day, cod_mes, cod_anio))

            cod_pago = obtener_siguiente_id(cur, "forma_de_pago", "codigo_tarjeta_de_credito")
            metodo = request.form['metodo_pago']
            monto_total = float(request.form['monto_total'])
            
            yape = f"YAPE-{cod_pago:03d}" if metodo == "Yape" else "No aplica"
            plin = f"PLIN-{cod_pago:03d}" if metodo == "Plin" else "No aplica"
            debito = f"DEB-{cod_pago:03d}" if metodo == "Debito" else "No aplica"
            efectivo = monto_total if metodo == "Efectivo" else 0.00
            
            cur.execute("""
                INSERT INTO forma_de_pago (codigo_tarjeta_de_credito, codigo_yape, codigo_plin, codigo_tarjeta_de_debito, efectivo)
                VALUES (%s, %s, %s, %s, %s);
            """, (cod_pago, yape, plin, debito, efectivo))

            cod_venta = obtener_siguiente_id(cur, "venta", "codigo_venta")
            cod_producto = request.form['codigo_producto']
            cantidad_vendida = int(request.form['cantidad'])

            cur.execute("""
                INSERT INTO venta (codigo_venta, codigo_cliente, fecha_venta, codigo_empleado, dia, producto, monto_total, codigo_forma_pago)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
            """, (cod_venta, request.form['codigo_cliente'], hoy, request.form['codigo_empleado'], 
                  cod_dia, cod_producto, monto_total, cod_pago))

            cur.execute("UPDATE producto SET cantidad_stock = cantidad_stock - %s WHERE codigo_producto = %s;",
                        (cantidad_vendida, cod_producto))
            cur.execute("UPDATE catalogo SET cantidad = cantidad - %s WHERE codigo_producto = %s;",
                        (cantidad_vendida, cod_producto))

            cod_comp = obtener_siguiente_id(cur, "comprobante_de_pago", "codigo_comprobante_pago")
            if request.form['tipo_comprobante'] == "Boleta":
                cur.execute("SELECT COUNT(*) AS total FROM comprobante_de_pago WHERE boleta <> 'No aplica';")
                boleta = f"B001-{cur.fetchone()['total'] + 1:04d}"
                factura = "No aplica"
            else:
                cur.execute("SELECT COUNT(*) AS total FROM comprobante_de_pago WHERE factura <> 'No aplica';")
                boleta = "No aplica"
                factura = f"F001-{cur.fetchone()['total'] + 1:04d}"

            cur.execute("""
                INSERT INTO comprobante_de_pago (codigo_comprobante_pago, boleta, factura, codigo_venta)
                VALUES (%s, %s, %s, %s);
            """, (cod_comp, boleta, factura, cod_venta))

            conn.commit()
            flash(f'¡Venta #{cod_venta} registrada! Comprobante: {boleta if boleta != "No aplica" else factura}')
        except Exception as e:
            conn.rollback()
            flash(f'Error al procesar la venta: {e}')
        return redirect(url_for('nueva_venta'))

    cur.execute("SELECT * FROM cliente ORDER BY codigo_cliente;")
    clientes = cur.fetchall()
    cur.execute("SELECT * FROM empleado ORDER BY codigo_empleado;")
    empleados = cur.fetchall()
    cur.execute("SELECT * FROM producto WHERE cantidad_stock > 0 ORDER BY codigo_producto;")
    productos = cur.fetchall()
    
    cur.execute("""
        SELECT v.codigo_venta, v.fecha_venta, c.nombre || ' ' || c.apellidos AS cliente,
               p.nombre_del_producto, v.monto_total,
               CASE 
                   WHEN cp.boleta IS NOT NULL AND cp.boleta <> 'No aplica' THEN cp.boleta
                   WHEN cp.factura IS NOT NULL AND cp.factura <> 'No aplica' THEN cp.factura
                   ELSE 'Sin comprobante'
               END AS comprobante
        FROM venta v
        JOIN cliente c ON v.codigo_cliente = c.codigo_cliente
        JOIN producto p ON v.producto = p.codigo_producto
        LEFT JOIN comprobante_de_pago cp ON v.codigo_venta = cp.codigo_venta
        ORDER BY v.codigo_venta DESC LIMIT 15;
    """)
    ventas = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('nueva_venta.html', clientes=clientes, empleados=empleados, productos=productos, ventas=ventas)

@app.route('/reporte')
def reporte():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT 
            Venta.Codigo_Venta, Venta.Fecha_Venta,
            Cliente.Nombre AS cliente_nombre, Cliente.Apellidos AS cliente_apellidos,
            Cliente.Direccion AS cliente_direccion, Cliente.Telefono AS cliente_telefono,
            Cliente.Email AS cliente_email, Cliente.DNI AS cliente_dni, Cliente.RUC AS cliente_ruc,
            Empleado.Nombre AS empleado_nombre, Empleado.Apellidos AS empleado_apellidos,
            Empleado.Rol AS empleado_rol, Empleado.RUC AS empleado_ruc,
            Producto.Nombre_del_Producto, Catalogo.Descripcion AS categoria,
            Producto.Precio, Catalogo.Cantidad, Venta.Monto_total,
            Forma_de_Pago.Codigo_Tarjeta_de_Credito, Forma_de_Pago.Codigo_Yape,
            Forma_de_Pago.Codigo_Plin, Forma_de_Pago.Codigo_Tarjeta_de_Debito,
            Forma_de_Pago.Efectivo, Comprobante_de_pago.Boleta, Comprobante_de_pago.Factura
        FROM Venta
        INNER JOIN Cliente ON Venta.Codigo_Cliente = Cliente.Codigo_Cliente
        INNER JOIN Empleado ON Venta.Codigo_Empleado = Empleado.Codigo_Empleado
        INNER JOIN Producto ON Venta.Producto = Producto.Codigo_Producto
        INNER JOIN Catalogo ON Producto.Codigo_Producto = Catalogo.Codigo_Producto
        INNER JOIN Forma_de_Pago ON Venta.Codigo_Forma_Pago = Forma_de_Pago.Codigo_Tarjeta_de_Credito
        INNER JOIN Comprobante_de_pago ON Venta.Codigo_Venta = Comprobante_de_pago.Codigo_Venta
        ORDER BY Venta.Codigo_Venta DESC;
    """)
    registros = cur.fetchall()
    total_recaudado = sum(float(r['monto_total']) for r in registros)
    cur.close()
    conn.close()
    return render_template('reporte.html', registros=registros, total_recaudado=total_recaudado)

if __name__ == '__main__':
    app.run(debug=True)