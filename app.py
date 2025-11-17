import sqlite3

# --- CONFIGURACIÓN DE LA BASE DE DATOS ---
DB_NAME = "restaurante_criollo.db"

def conectar():
    return sqlite3.connect(DB_NAME)

def crear_tablas():
    """Crea las tablas necesarias con todas las restricciones de la tarea."""
    conn = conectar()
    cursor = conn.cursor()
    
    # 1. Tabla Clientes (Requisito: PRIMARY KEY, UNIQUE)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Clientes (
            id_cliente INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            dni TEXT UNIQUE,
            email TEXT
        )
    ''')
    
    # 2. Tabla Platos (Antes Productos) (Requisito: CHECK, NOT NULL)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Platos (
            id_plato INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            precio REAL NOT NULL CHECK(precio > 0),
            stock_diario INTEGER NOT NULL CHECK(stock_diario >= 0)
        )
    ''')

    # 3. Índice para búsquedas rápidas (Requisito: Índices)
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_nombre_plato ON Platos(nombre)')

    # 4. Tabla Ventas (Requisito: FOREIGN KEY, DEFAULT)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Ventas (
            id_venta INTEGER PRIMARY KEY AUTOINCREMENT,
            id_cliente INTEGER,
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total REAL,
            FOREIGN KEY(id_cliente) REFERENCES Clientes(id_cliente)
        )
    ''')
    
    # 5. Tabla DetalleVenta (Relación muchos a muchos)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS DetalleVenta (
            id_detalle INTEGER PRIMARY KEY AUTOINCREMENT,
            id_venta INTEGER,
            id_plato INTEGER,
            cantidad INTEGER CHECK(cantidad > 0),
            subtotal REAL,
            FOREIGN KEY(id_venta) REFERENCES Ventas(id_venta),
            FOREIGN KEY(id_plato) REFERENCES Platos(id_plato)
        )
    ''')
    
    conn.commit()
    conn.close()

# --- FUNCIONES CRUD (EL CORAZÓN DE LA APP) ---

def agregar_plato(nombre, precio, stock):
    conn = conectar()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO Platos (nombre, precio, stock_diario) VALUES (?, ?, ?)", (nombre, precio, stock))
        conn.commit()
        print(f"✅ ¡Plato '{nombre}' agregado al menú!")
    except Exception as e:
        print(f"❌ Error al agregar: {e}")
    finally:
        conn.close()

def ver_menu():
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM Platos")
    platos = cursor.fetchall()
    print("\n" + "="*50)
    print(f"{'ID':<5} {'Plato Criollo':<25} {'Precio':<10} {'Raciones':<10}")
    print("-" * 50)
    for p in platos:
        print(f"{p[0]:<5} {p[1]:<25} S/.{p[2]:<8.2f} {p[3]:<10}")
    print("="*50 + "\n")
    conn.close()

def realizar_venta(id_cliente, id_plato, cantidad):
    """Gestiona la venta con TRANSACCIONES (ACID). Si falla algo, no cobra."""
    conn = conectar()
    cursor = conn.cursor()
    
    try:
        print("🔄 Procesando pedido...")
        # INICIO DE TRANSACCIÓN
        
        # 1. Verificar si hay raciones (Stock)
        cursor.execute("SELECT precio, stock_diario, nombre FROM Platos WHERE id_plato = ?", (id_plato,))
        resultado = cursor.fetchone()
        
        if not resultado:
            print("❌ El plato no existe.")
            return

        precio_unitario, stock_actual, nombre_plato = resultado
        
        if stock_actual < cantidad:
            print(f"❌ ¡Lo sentimos! No quedan suficientes raciones de {nombre_plato}.")
            return # Cancela todo

        # 2. Calcular total
        total = precio_unitario * cantidad

        # 3. Crear el registro de Venta
        cursor.execute("INSERT INTO Ventas (id_cliente, total) VALUES (?, ?)", (id_cliente, total))
        id_venta = cursor.lastrowid # Capturamos el ID de la venta recién creada
        
        # 4. Crear el Detalle de la Venta
        cursor.execute("INSERT INTO DetalleVenta (id_venta, id_plato, cantidad, subtotal) VALUES (?, ?, ?, ?)", 
                       (id_venta, id_plato, cantidad, total))
        
        # 5. Descontar las raciones (Update Stock)
        cursor.execute("UPDATE Platos SET stock_diario = stock_diario - ? WHERE id_plato = ?", (cantidad, id_plato))
        
        # CONFIRMAR CAMBIOS (COMMIT) - Aquí es donde se guarda de verdad
        conn.commit()
        print(f"✅ ¡Venta exitosa! Cliente pagó: S/.{total:.2f}")
        print(f"   (Se descontaron {cantidad} platos de {nombre_plato})")
        
    except Exception as e:
        # SI ALGO FALLA, DESHACER TODO (ROLLBACK)
        conn.rollback()
        print(f"❌ Error crítico en la transacción: {e}")
    finally:
        conn.close()

def reporte_ventas_del_dia():
    """Usa JOINS para mostrar ventas con nombres de clientes."""
    conn = conectar()
    cursor = conn.cursor()
    # Query avanzada con JOIN
    query = '''
        SELECT v.id_venta, c.nombre, p.nombre, v.total, v.fecha 
        FROM Ventas v
        JOIN Clientes c ON v.id_cliente = c.id_cliente
        JOIN DetalleVenta dv ON v.id_venta = dv.id_venta
        JOIN Platos p ON dv.id_plato = p.id_plato
        ORDER BY v.id_venta DESC
    '''
    cursor.execute(query)
    ventas = cursor.fetchall()
    print("\n--- REPORTE DE VENTAS (INNER JOIN) ---")
    print(f"{'ID':<5} {'Cliente':<15} {'Plato Vendido':<20} {'Total':<10} {'Fecha'}")
    print("-" * 70)
    for v in ventas:
        print(f"{v[0]:<5} {v[1]:<15} {v[2]:<20} S/.{v[3]:<8.2f} {v[4]}")
    print("-" * 70 + "\n")
    conn.close()

# --- MENÚ PRINCIPAL DE LA APP ---
def main():
    crear_tablas()
    
    # Insertar un cliente "Mozo/Genérico" automáticamente para probar
    conn = conectar()
    try:
        conn.execute("INSERT INTO Clientes (id_cliente, nombre, dni) VALUES (1, 'Mesa 1', '00000001')")
        conn.commit()
    except sqlite3.IntegrityError:
        pass # El cliente ya existe
    finally:
        conn.close()

    while True:
        print("\n🍲 RESTAURANTE 'EL SABOR CRIOLLO' - GESTIÓN 🍲")
        print("1. Agregar Plato al Menú (Insert)")
        print("2. Ver Carta / Stock (Select)")
        print("3. Registrar Pedido (Transacción Venta)")
        print("4. Reporte de Ventas del Día (Join)")
        print("5. Salir")
        
        opcion = input(">> Elige una opción: ")
        
        if opcion == '1':
            nom = input("Nombre del Plato: ")
            prec = float(input("Precio (S/.): "))
            stock = int(input("Raciones disponibles: "))
            agregar_plato(nom, prec, stock)
        elif opcion == '2':
            ver_menu()
        elif opcion == '3':
            ver_menu()
            print("--- NUEVO PEDIDO ---")
            # Usamos el cliente 1 por defecto para agilizar
            id_p = int(input("ID del Plato a pedir: "))
            cant = int(input("Cantidad de platos: "))
            realizar_venta(1, id_p, cant) 
        elif opcion == '4':
            reporte_ventas_del_dia()
        elif opcion == '5':
            print("Cerrando sistema...")
            break
        else:
            print("Opción no válida")

if __name__ == "__main__":
    main()