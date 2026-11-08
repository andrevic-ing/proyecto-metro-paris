# -*- coding: utf-8 -*-
"""
El Escape de los Coleccionistas en el Metro de París
Modelación de Sistemas en Redes - Trimestre 2627-1 - Universidad Metropolitana

Integrantes: Andrea (Parte 1) y Antony (Parte 2)

USO:
    python escape_metro.py                      (lee input.txt y escribe output.txt)
    python escape_metro.py entrada.txt salida.txt

ORGANIZACIÓN DEL ARCHIVO (todo va en UN solo .py porque se entregan 3 archivos:
este programa, input.txt y output.txt):

    PARTE 1  (Andrea)  -> secciones 1 a 6
        1. Estructuras de datos y representación del grafo (lista de adyacencias)
        2. Cola de prioridad propia (MinHeap)
        3. Lector y validador de input.txt
        4. Dijkstra con transbordos, cierres de línea y retrasos
        5. Escritor de output.txt
    PARTE 2  (Antony)  -> sección 6
        6. Colisiones, sincronización y desfase de salida
    7. main()

REPRESENTACIÓN ELEGIDA (Clase 03 de los apuntes): LISTA DE ADYACENCIAS.
    Justificación para la defensa:
      - El metro es un grafo "ralo": cada estación tiene pocos túneles saliendo
        (2, 3, 4), muy lejos de los n-1 posibles. Una matriz de adyacencias
        gastaría n*n espacios casi todos vacíos; la lista usa solo el espacio
        necesario (ventaja que dice la Clase 03).
      - Dijkstra solo necesita, para cada estación, recorrer los túneles que
        SALEN de ella. La lista da exactamente eso sin revisar ceros.
      - La desventaja de la lista (es difícil localizar un arco específico) no
        nos afecta porque nunca buscamos un túnel concreto, solo recorremos todos.
      - Es dirigido (G = (V, E) del enunciado): cada túnel es un arco con
        sentido; si un túnel es de doble vía, el input trae los dos arcos.
"""

import sys
from collections import namedtuple

INFINITO = float('inf')


# ======================================================================
# 1. ESTRUCTURAS DE DATOS
# ======================================================================

class ErrorDeEntrada(Exception):
    """Se lanza cuando input.txt está mal formado (con mensaje claro)."""
    pass


class Tunel(object):
    """Un arco dirigido del grafo: origen -> destino, con peso y línea."""
    __slots__ = ('origen', 'destino', 'tiempo', 'linea')

    def __init__(self, origen, destino, tiempo, linea):
        self.origen = origen
        self.destino = destino
        self.tiempo = tiempo      # tiempo de viaje del tren, en minutos
        self.linea = linea        # nombre de la línea, p. ej. "L1"


class Cierre(object):
    """Ventana [inicio, fin) en la que NO se puede iniciar un transbordo
    desde ni hacia la línea indicada."""
    __slots__ = ('linea', 'inicio', 'fin')

    def __init__(self, linea, inicio, fin):
        self.linea = linea
        self.inicio = inicio
        self.fin = fin


# Un Paso es una fila de la ruta: "en el minuto X el personaje está en la
# estación Y, y acaba de hacer EVENTO". (namedtuple = tupla con nombres.)
Paso = namedtuple('Paso', ['minuto', 'estacion', 'linea', 'evento', 'desde', 'salida'], defaults=(None, None))

EV_ORIGEN = 'ORIGEN'            # punto de partida
EV_VIAJE = 'VIAJE'              # llegó a la estación en tren por 'linea'
EV_TRANSBORDO = 'TRANSBORDO'    # terminó el transbordo hacia 'linea'
EV_ESPERA = 'ESPERA'            # esperó porque el transbordo estaba clausurado


class Ruta(object):
    """Resultado de un camino mínimo para UN personaje."""

    def __init__(self, salida, pasos):
        self.salida = salida            # minuto en que empieza a moverse
        self.pasos = pasos              # lista de Paso, en orden
        self.llegada = pasos[-1].minuto  # minuto en que llega al búnker

    @property
    def duracion(self):
        """Tiempo de viaje (sin contar la espera antes de salir)."""
        return self.llegada - self.salida


class Problema(object):
    """Todo lo que se lee de input.txt, guardado como lista de adyacencias."""

    def __init__(self):
        self.transbordo = {}    # id de estación -> tiempo de transbordo interno
        self.ady = {}           # id de estación -> lista de Tunel que SALEN de ella
        self.num_tuneles = 0
        self.origen_p = None    # origen de Pierre
        self.origen_a = None    # origen de Amélie
        self.destino_p = None   # compuerta D1 (Pierre)
        self.destino_a = None   # compuerta D2 (Amélie)
        self.cierres = []       # lista de Cierre
        self.retrasos = {}      # línea -> factor que multiplica el tiempo de viaje
        self.advertencias = []  # avisos no fatales al leer el archivo

    def tiempo_tunel(self, tunel):
        """Tiempo real de un túnel (aplica el retraso si su línea lo tiene)."""
        return tunel.tiempo * self.retrasos.get(tunel.linea, 1)

    def primer_instante_permitido(self, linea_a, linea_b, t):
        """Primer minuto >= t en que se puede INICIAR un transbordo entre las
        líneas linea_a y linea_b. Si hay cierre, se espera a que termine.
        Devuelve INFINITO si el cierre dura para siempre."""
        cambio = True
        while cambio:
            cambio = False
            for c in self.cierres:
                if c.linea in (linea_a, linea_b) and c.inicio <= t < c.fin:
                    t = c.fin
                    cambio = True
        return t


# ======================================================================
# 2. COLA DE PRIORIDAD PROPIA (heap binario mínimo)
#    La Clase 06 dice que las mejoras de Dijkstra consisten en mejorar la
#    estructura de datos: en vez de buscar el mínimo recorriendo todo el
#    conjunto Q (O(n) cada vez), el heap lo saca en O(log n).
# ======================================================================

class MinHeap(object):
    """Heap binario guardado en una lista: el hijo de i está en 2i+1 y 2i+2,
    el padre de i está en (i-1)//2. Siempre el menor queda en la posición 0."""

    def __init__(self):
        self._a = []

    def __len__(self):
        return len(self._a)

    def push(self, elemento):
        a = self._a
        a.append(elemento)
        i = len(a) - 1
        while i > 0:                       # "subir" mientras sea menor que el padre
            padre = (i - 1) // 2
            if a[padre] <= a[i]:
                break
            a[padre], a[i] = a[i], a[padre]
            i = padre

    def pop(self):
        a = self._a
        if not a:
            raise IndexError("pop de un heap vacío")
        menor = a[0]
        ultimo = a.pop()
        if a:
            a[0] = ultimo
            i = 0
            n = len(a)
            while True:                    # "bajar" mientras algún hijo sea menor
                izq = 2 * i + 1
                der = izq + 1
                m = i
                if izq < n and a[izq] < a[m]:
                    m = izq
                if der < n and a[der] < a[m]:
                    m = der
                if m == i:
                    break
                a[i], a[m] = a[m], a[i]
                i = m
        return menor


# ======================================================================
# 3. LECTOR Y VALIDADOR DE input.txt
# ======================================================================
#
# Formato (igual al ejemplo del enunciado):
#
#   # comentario                      <- las líneas con # se ignoran
#   15 22                             <- número de estaciones, número de túneles
#   1 2                               <- (n líneas) estación | tiempo de transbordo
#   ...
#   1 2 4 L1                          <- (m líneas) origen | destino | tiempo | línea
#   ...
#   1 12 7 8                          <- misión: origen P | origen A | destino P | destino A
#
# EXTENSIÓN (el enunciado dice que el archivo "puede especificar" cierres y
# retrasos pero no muestra cómo; este es el formato que definimos, opcional,
# después de la línea de la misión):
#
#   CIERRE L4 10 20     <- no se puede iniciar un transbordo desde/hacia L4
#                          entre el minuto 10 (incluido) y el 20 (excluido)
#   CIERRE L4           <- L4 no permite transbordos nunca
#   RETRASO L9          <- la línea L9 duplica su tiempo de viaje
#   RETRASO L9 3        <- la línea L9 multiplica por 3 su tiempo de viaje

def _entero(texto, num_linea, nombre, minimo=0):
    try:
        valor = int(texto)
    except ValueError:
        raise ErrorDeEntrada("Línea %d: '%s' debería ser un número entero (%s)."
                             % (num_linea, texto, nombre))
    if valor < minimo:
        raise ErrorDeEntrada("Línea %d: %s no puede ser menor que %d (vale %d)."
                             % (num_linea, nombre, minimo, valor))
    return valor


class _Lector(object):
    """Recorre las líneas útiles del archivo (sin comentarios ni vacías)."""

    def __init__(self, lineas):
        self.lineas = lineas
        self.pos = 0

    def quedan(self):
        return self.pos < len(self.lineas)

    def tomar(self, cantidad, descripcion):
        if not self.quedan():
            raise ErrorDeEntrada("El archivo terminó antes de tiempo: falta %s."
                                 % descripcion)
        num, tokens = self.lineas[self.pos]
        self.pos += 1
        if len(tokens) != cantidad:
            raise ErrorDeEntrada("Línea %d: se esperaban %d valores (%s) pero hay %d."
                                 % (num, cantidad, descripcion, len(tokens)))
        return num, tokens


def leer_input(ruta_archivo):
    """Lee input.txt y devuelve un objeto Problema. Lanza ErrorDeEntrada si
    algo está mal."""
    try:
        # utf-8-sig: tolera el BOM que a veces agrega el Bloc de notas de Windows
        with open(ruta_archivo, 'r', encoding='utf-8-sig') as f:
            crudas = f.readlines()
    except FileNotFoundError:
        raise ErrorDeEntrada("No se encontró el archivo de entrada: %s" % ruta_archivo)

    lineas = []
    for i, texto in enumerate(crudas, start=1):
        texto = texto.split('#', 1)[0].strip()      # quitar comentarios
        if texto != '':
            lineas.append((i, texto.split()))
    lector = _Lector(lineas)
    p = Problema()

    # --- número de estaciones y de túneles
    num, t = lector.tomar(2, "número de estaciones y número de túneles")
    n = _entero(t[0], num, "el número de estaciones", 1)
    m = _entero(t[1], num, "el número de túneles", 0)
    p.num_tuneles = m

    # --- estaciones con su tiempo de transbordo
    for _ in range(n):
        num, t = lector.tomar(2, "estación y tiempo de transbordo")
        est = _entero(t[0], num, "el ID de la estación")
        tr = _entero(t[1], num, "el tiempo de transbordo")
        if est in p.transbordo:
            raise ErrorDeEntrada("Línea %d: la estación %d está repetida." % (num, est))
        p.transbordo[est] = tr
        p.ady[est] = []

    # --- túneles
    for _ in range(m):
        num, t = lector.tomar(4, "túnel: origen, destino, tiempo y línea")
        o = _entero(t[0], num, "la estación de origen del túnel")
        d = _entero(t[1], num, "la estación de destino del túnel")
        w = _entero(t[2], num, "el tiempo de viaje")
        linea = t[3].upper()
        if o not in p.ady or d not in p.ady:
            raise ErrorDeEntrada("Línea %d: el túnel %d->%d usa una estación que no existe."
                                 % (num, o, d))
        p.ady[o].append(Tunel(o, d, w, linea))

    # --- datos de la misión
    num, t = lector.tomar(4, "datos de la misión (origen P, origen A, destino P, destino A)")
    p.origen_p = _entero(t[0], num, "el origen de Pierre")
    p.origen_a = _entero(t[1], num, "el origen de Amélie")
    p.destino_p = _entero(t[2], num, "el destino de Pierre (compuerta D1)")
    p.destino_a = _entero(t[3], num, "el destino de Amélie (compuerta D2)")
    for nombre, est in (("origen de Pierre", p.origen_p), ("origen de Amélie", p.origen_a),
                        ("destino de Pierre", p.destino_p), ("destino de Amélie", p.destino_a)):
        if est not in p.ady:
            raise ErrorDeEntrada("Línea %d: el %s (estación %d) no existe." % (num, nombre, est))

    # --- directivas opcionales: CIERRE / RETRASO
    while lector.quedan():
        num, tokens = lector.lineas[lector.pos]
        lector.pos += 1
        palabra = tokens[0].upper()
        if palabra in ('CIERRE', 'CLAUSURA', 'CLAUSURADA'):
            if len(tokens) not in (2, 4):
                raise ErrorDeEntrada("Línea %d: use 'CIERRE <línea> [inicio fin]'." % num)
            linea = tokens[1].upper()
            if len(tokens) == 4:
                ini = _entero(tokens[2], num, "el inicio del cierre")
                fin = _entero(tokens[3], num, "el fin del cierre")
                if fin <= ini:
                    raise ErrorDeEntrada("Línea %d: el fin del cierre debe ser mayor que el inicio."
                                         % num)
            else:
                ini, fin = 0, INFINITO
            p.cierres.append(Cierre(linea, ini, fin))
        elif palabra in ('RETRASO', 'DEMORA'):
            if len(tokens) not in (2, 3):
                raise ErrorDeEntrada("Línea %d: use 'RETRASO <línea> [factor]'." % num)
            factor = 2 if len(tokens) == 2 else _entero(tokens[2], num, "el factor de retraso", 1)
            p.retrasos[tokens[1].upper()] = factor
        else:
            p.advertencias.append("Línea %d ignorada (no se reconoce): %s"
                                  % (num, ' '.join(tokens)))
    return p


# ======================================================================
# 4. CAMINO DE COSTO MÍNIMO (Dijkstra) PARA UN PERSONAJE
# ======================================================================
#
# Idea: el transbordo cuesta tiempo SOLO si cambias de línea dentro de una
# estación. Por eso el "nodo" de Dijkstra no es solo la estación sino el par
# (estación, línea por la que llegué). Así el costo del transbordo se suma
# exactamente cuando el siguiente túnel es de otra línea.
#
# La etiqueta de cada estado es el MINUTO ABSOLUTO de llegada (no la duración),
# porque los cierres de línea dependen de la hora del reloj de la operación.
# Esto sigue siendo correcto porque llegar antes nunca perjudica (se puede
# esperar), y los pesos no son negativos (por eso Dijkstra y no Bellman-Ford).

def camino_minimo(problema, origen, destino, t_inicio=0):
    """Devuelve la Ruta que llega más temprano de 'origen' a 'destino'
    saliendo en el minuto t_inicio, o None si no hay camino."""
    inicio = (origen, None)                 # al inicio no se viene por ninguna línea
    dist = {inicio: t_inicio}               # estado -> mejor minuto de llegada conocido
    previo = {inicio: (None, [Paso(t_inicio, origen, None, EV_ORIGEN)])}
    cola = MinHeap()
    secuencia = 0                           # desempata y evita comparar None con texto
    cola.push((t_inicio, secuencia, origen, None))

    while len(cola) > 0:
        t, _, u, linea = cola.pop()
        estado = (u, linea)
        if t > dist.get(estado, INFINITO):
            continue                        # entrada vieja: ya se encontró algo mejor
        if u == destino:                    # la primera vez que sale el destino es la mejor
            return _armar_ruta(previo, estado, t_inicio)

        for tunel in problema.ady[u]:
            t_salida = t
            pasos = []
            if linea is not None and linea != tunel.linea:
                # cambio de línea: se debe hacer el transbordo de la estación u
                t_ini = problema.primer_instante_permitido(linea, tunel.linea, t)
                if t_ini == INFINITO:
                    continue                # ese transbordo nunca está permitido
                if t_ini > t:
                    pasos.append(Paso(t_ini, u, linea, EV_ESPERA))
                t_salida = t_ini + problema.transbordo[u]
                pasos.append(Paso(t_salida, u, tunel.linea, EV_TRANSBORDO))
            t_llegada = t_salida + problema.tiempo_tunel(tunel)
            pasos.append(Paso(t_llegada, tunel.destino, tunel.linea, EV_VIAJE, u, t_salida))

            nuevo = (tunel.destino, tunel.linea)
            if t_llegada < dist.get(nuevo, INFINITO):
                dist[nuevo] = t_llegada
                previo[nuevo] = (estado, pasos)
                secuencia += 1
                cola.push((t_llegada, secuencia, tunel.destino, tunel.linea))
    return None


def _armar_ruta(previo, estado_final, t_inicio):
    """Recorre 'previo' hacia atrás desde el destino y arma la lista de pasos."""
    bloques = []
    estado = estado_final
    while estado is not None:
        anterior, pasos = previo[estado]
        bloques.append(pasos)
        estado = anterior
    bloques.reverse()
    todos = [paso for bloque in bloques for paso in bloque]
    return Ruta(t_inicio, todos)


# ======================================================================
# 5. ESCRITOR DE output.txt
# ======================================================================

class Resultado(object):
    """Lo que la Parte 2 le entrega al escritor de output."""

    def __init__(self, ruta_p, ruta_a, verificado=False, nota=''):
        self.ruta_p = ruta_p            # Ruta de Pierre (minutos ya con su desfase)
        self.ruta_a = ruta_a            # Ruta de Amélie
        self.verificado = verificado    # True si ya se comprobó que no hay colisiones
        self.nota = nota

    @property
    def tiempo_total(self):
        return max(self.ruta_p.llegada, self.ruta_a.llegada)

    @property
    def sincronizado(self):
        return self.ruta_p.llegada == self.ruta_a.llegada


def _lineas_de_ruta(ruta, compuerta):
    salida = []
    ultimo_indice = len(ruta.pasos) - 1
    for i, paso in enumerate(ruta.pasos):
        if paso.evento == EV_ORIGEN:
            texto = 'Origen - Inicia Movimiento' if ruta.salida > 0 else 'Origen'
            if i == ultimo_indice:
                texto += ' - Destino Compuerta ' + compuerta
        elif i == ultimo_indice:
            texto = 'Destino Compuerta ' + compuerta
        elif paso.evento == EV_VIAJE:
            texto = 'Viaje ' + paso.linea
        elif paso.evento == EV_TRANSBORDO:
            texto = 'Termina Transbordo a ' + paso.linea
        else:  # EV_ESPERA
            texto = 'Espera por cierre de línea'
        salida.append('Minuto %d: Estación %d (%s)' % (paso.minuto, paso.estacion, texto))
    return salida


def construir_reporte(resultado, motivo_error=''):
    """Arma el texto completo de output.txt (formato del enunciado)."""
    l = ['=== PLAN DE ESCAPE CONFIGURADO ===']
    if resultado is None:
        l.append('No existe un plan de escape que cumpla todas las restricciones.')
        l.append('')
        l.append('Resultado de Sincronización: FALLO. ' + motivo_error)
        return '\n'.join(l) + '\n'

    rp, ra = resultado.ruta_p, resultado.ruta_a
    l.append('Tiempo Total de la Operación: %d minutos' % resultado.tiempo_total)
    l.append('')
    l.append('[PROGRAMACIÓN DE SALIDAS]')
    for nombre, ruta in (('Pierre', rp), ('Amélie', ra)):
        linea = '* %s arranca en el minuto: %d' % (nombre, ruta.salida)
        if ruta.salida > 0:
            linea += ' (Debe esperar %d minutos en su estación de origen)' % ruta.salida
        l.append(linea)
    l.append('')
    l.append('[RUTA DE PIERRE (Tiempo total de viaje: %d min)]' % rp.duracion)
    l.extend(_lineas_de_ruta(rp, 'D1'))
    l.append('')
    l.append('[RUTA DE AMÉLIE (Tiempo total de viaje: %d min)]' % ra.duracion)
    l.extend(_lineas_de_ruta(ra, 'D2'))
    l.append('')
    if resultado.sincronizado:
        l.append('Resultado de Sincronización: ÉXITO. Llegada simultánea en el minuto %d.'
                 % resultado.tiempo_total)
    else:
        l.append('Resultado de Sincronización: FALLO. Pierre llega en el minuto %d y '
                 'Amélie en el minuto %d.' % (rp.llegada, ra.llegada))
    return '\n'.join(l) + '\n'


def escribir_output(resultado, ruta_archivo, motivo_error=''):
    with open(ruta_archivo, 'w', encoding='utf-8') as f:
        f.write(construir_reporte(resultado, motivo_error))


# ======================================================================
# 6. PARTE 2 (ANTONY): COLISIONES, SINCRONIZACIÓN Y DESFASE
# ======================================================================
#
# LO QUE YA TIENES DE LA PARTE 1 (no hay que reescribirlo):
#   - leer_input(ruta) -> Problema (problema.ady, .transbordo, .cierres, ...)
#   - camino_minimo(problema, origen, destino, t_inicio) -> Ruta o None
#         Ruta.pasos = lista de Paso(minuto, estacion, linea, evento), con
#         minutos ABSOLUTOS (ya incluyen t_inicio, es decir, el desfase).
#   - Resultado(ruta_p, ruta_a, verificado, nota) y escribir_output(...)
#
# LO QUE FALTA (tu parte):
#   (a) Condición de no-colisión TEMPORAL: Pierre y Amélie no pueden estar en
#       la misma estación en el mismo minuto.
#   (b) Condición de no-colisión ESPACIAL: no usar el mismo túnel al mismo
#       tiempo en sentidos opuestos, ni viajar en el mismo tren.
#   (c) Si las rutas mínimas independientes chocan, buscar otra combinación
#       (otra ruta, o esperar) que NO choque y minimice T_max = max(T_P, T_A).
#       Ojo: camino_minimo(..., t_inicio) ya acepta una hora de salida distinta.
#   (d) Desfase: el que llegaría antes espera en su origen; ambos deben llegar
#       en el mismo minuto.
#   (e) Casos límite: sin ruta, mismo origen, etc.
#
# Al terminar, devuelve Resultado(..., verificado=True).

def intervalos_estacion(ruta):
    """Devuelve una lista de (estacion, inicio, fin): en qué estaciones
    estuvo la persona y durante qué minutos."""
    intervalos = []
    pasos = ruta.pasos
    for i in range(len(pasos)):
        paso = pasos[i]
        if paso.evento == EV_ORIGEN or paso.evento == EV_VIAJE:
            inicio = paso.minuto
            fin = inicio
            for siguiente in pasos[i + 1:]:
                if siguiente.evento == EV_VIAJE:
                    fin = siguiente.salida
                    break
            intervalos.append((paso.estacion, inicio, fin))
    return intervalos

def choque_en_estacion(ruta_p, ruta_a):
    """True si Pierre y Amélie están en la misma estación a la vez."""
    for (est_p, ini_p, fin_p) in intervalos_estacion(ruta_p):
        for (est_a, ini_a, fin_a) in intervalos_estacion(ruta_a):
            if est_p == est_a and ini_p <= fin_a and ini_a <= fin_p:
                return True
    return False

def choque_en_tunel(ruta_p, ruta_a):
    """True si usan el mismo túnel en sentidos opuestos al mismo tiempo,
    o viajan en el mismo tren."""
    viajes_p = [x for x in ruta_p.pasos if x.evento == EV_VIAJE]
    viajes_a = [x for x in ruta_a.pasos if x.evento == EV_VIAJE]
    for vp in viajes_p:
        for va in viajes_a:
            if vp.linea != va.linea:
                continue
            sentido_opuesto = (vp.desde == va.estacion and vp.estacion == va.desde)
            mismo_sentido = (vp.desde == va.desde and vp.estacion == va.estacion)
            se_traslapan = vp.salida < va.minuto and va.salida < vp.minuto
            if sentido_opuesto and se_traslapan:
                return True
            if mismo_sentido and vp.salida == va.salida:
                return True
    return False


def verificar_colisiones(problema, ruta_p, ruta_a):
    """Devuelve True si NO hay colisiones entre ambas rutas."""
    if choque_en_estacion(ruta_p, ruta_a):
        return False
    if choque_en_tunel(ruta_p, ruta_a):
        return False
    return True


def resolver(problema):
    """PROVISIONAL (Parte 1): rutas mínimas independientes + desfase simple,
    SIN verificar colisiones. Antony debe reemplazar esta función.
    Devuelve (Resultado, motivo_error)."""
    rp = camino_minimo(problema, problema.origen_p, problema.destino_p, 0)
    if rp is None:
        return None, 'Pierre no puede llegar al búnker (no existe ruta).'
    ra = camino_minimo(problema, problema.origen_a, problema.destino_a, 0)
    if ra is None:
        return None, 'Amélie no puede llegar al búnker (no existe ruta).'
    # el que tarda menos espera en su origen la diferencia
    if rp.duracion > ra.duracion:
        ra = camino_minimo(problema, problema.origen_a, problema.destino_a,
                           rp.duracion - ra.duracion)
    elif ra.duracion > rp.duracion:
        rp = camino_minimo(problema, problema.origen_p, problema.destino_p,
                           ra.duracion - rp.duracion)
    return Resultado(rp, ra, verificado=False,
                     nota='Provisional: sin verificar colisiones'), ''


# ======================================================================
# 7. PROGRAMA PRINCIPAL
# ======================================================================

def main(argumentos):
    ruta_in = argumentos[1] if len(argumentos) > 1 else 'input.txt'
    ruta_out = argumentos[2] if len(argumentos) > 2 else 'output.txt'
    try:
        problema = leer_input(ruta_in)
    except ErrorDeEntrada as e:
        print('ERROR en el archivo de entrada: %s' % e)
        return 1
    for aviso in problema.advertencias:
        print('AVISO: ' + aviso)

    resultado, motivo = resolver(problema)
    escribir_output(resultado, ruta_out, motivo)

    if resultado is None:
        print('No hay plan de escape: ' + motivo)
    else:
        print('Plan generado en %s (tiempo total: %d minutos).'
              % (ruta_out, resultado.tiempo_total))
        if not resultado.verificado:
            print('AVISO: el plan NO está verificado contra colisiones '
                  '(Parte 2 pendiente).')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
