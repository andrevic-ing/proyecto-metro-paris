# -*- coding: utf-8 -*-
"""Pruebas de la Parte 2. Se corre con:  python pruebas_parte2.py"""
import os
import random
import tempfile
import unittest

import escape_metro as em

AQUI = os.path.dirname(os.path.abspath(__file__))
MOTIVO_SIN_PLAN = 'No existe ningún plan de escape sin colisiones con llegada simultánea.'

OUTPUT_ESPERADO = """=== PLAN DE ESCAPE CONFIGURADO ===
Tiempo Total de la Operación: 28 minutos

[PROGRAMACIÓN DE SALIDAS]
* Pierre arranca en el minuto: 0
* Amélie arranca en el minuto: 6 (Debe esperar 6 minutos en su estación de origen)

[RUTA DE PIERRE (Tiempo total de viaje: 28 min)]
Minuto 0: Estación 1 (Origen)
Minuto 4: Estación 2 (Viaje L1)
Minuto 7: Estación 2 (Termina Transbordo a L4)
Minuto 15: Estación 5 (Viaje L4)
Minuto 21: Estación 6 (Viaje L4)
Minuto 28: Estación 7 (Destino Compuerta D1)

[RUTA DE AMÉLIE (Tiempo total de viaje: 22 min)]
Minuto 6: Estación 12 (Origen - Inicia Movimiento)
Minuto 11: Estación 14 (Viaje L9)
Minuto 17: Estación 13 (Viaje L9)
Minuto 19: Estación 13 (Termina Transbordo a L2)
Minuto 28: Estación 8 (Destino Compuerta D2)

Resultado de Sincronización: ÉXITO. Llegada simultánea en el minuto 28.
"""


def cargar_archivo(nombre):
    return em.leer_input(os.path.join(AQUI, nombre))


def cargar(texto):
    fd, ruta = tempfile.mkstemp(suffix='.txt')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(texto)
    try:
        return em.leer_input(ruta)
    finally:
        os.remove(ruta)


def grafo(transbordos, tuneles, mision, extra=''):
    """Arma un Problema. transbordos es la lista de tiempos de las estaciones
    1, 2, 3...; tuneles y extra son texto con el formato de input.txt."""
    filas = [x.strip() for x in tuneles.split(',')]
    estaciones = ['%d %d' % par for par in enumerate(transbordos, start=1)]
    return cargar('%d %d\n%s\n%s\n%s\n%s\n' % (
        len(transbordos), len(filas), '\n'.join(estaciones), '\n'.join(filas), mision, extra))


def estaciones(ruta):
    return [x.estacion for x in ruta.pasos if x.evento in (em.EV_ORIGEN, em.EV_VIAJE)]


class Base(unittest.TestCase):
    def resolver_con_exito(self, problema):
        """Prueba (c): todo éxito llega a la vez, no choca y está verificado."""
        res, motivo = em.resolver(problema)
        self.assertIsNotNone(res, motivo)
        self.assertEqual(motivo, '')
        self.assertEqual(res.ruta_p.llegada, res.ruta_a.llegada)
        self.assertTrue(em.verificar_colisiones(problema, res.ruta_p, res.ruta_a))
        self.assertTrue(res.verificado)
        return res

    def assertSinPlan(self, problema):
        self.assertEqual(em.resolver(problema), (None, MOTIVO_SIN_PLAN))


class PruebasDelEncargo(Base):
    """Los cuatro archivos del repositorio con su respuesta conocida."""

    def test_input_linea_por_linea(self):
        res = self.resolver_con_exito(cargar_archivo('input.txt'))
        self.assertEqual(em.construir_reporte(res), OUTPUT_ESPERADO)

    def test_output_guardado_esta_al_dia(self):
        with open(os.path.join(AQUI, 'output.txt'), encoding='utf-8') as f:
            self.assertEqual(f.read(), OUTPUT_ESPERADO)

    def test_alternativa(self):
        res = self.resolver_con_exito(cargar_archivo('prueba_alternativa.txt'))
        self.assertEqual(res.tiempo_total, 6)
        self.assertEqual((res.ruta_p.salida, estaciones(res.ruta_p)), (0, [1, 4, 5]))
        self.assertEqual((res.ruta_a.salida, estaciones(res.ruta_a)), (2, [3, 2, 6]))

    def test_tunel(self):
        self.assertSinPlan(cargar_archivo('prueba_tunel.txt'))

    def test_sin_ruta(self):
        res, motivo = em.resolver(cargar_archivo('prueba_sin_ruta.txt'))
        self.assertIsNone(res)
        self.assertEqual(motivo, 'Amélie no puede llegar al búnker (no existe ruta).')


class PruebasResolver(Base):
    CON_CIERRE = ([1, 1, 1, 1, 1, 1],
                  '1 2 2 L1, 2 3 2 L2, 1 4 4 L3, 4 3 4 L3, 5 6 3 L9', '1 5 3 6')

    def test_a_cierre_cambia_la_ruta_optima(self):
        res = self.resolver_con_exito(grafo(*self.CON_CIERRE))
        self.assertEqual((res.tiempo_total, estaciones(res.ruta_p)), (5, [1, 2, 3]))
        res = self.resolver_con_exito(grafo(*self.CON_CIERRE, extra='CIERRE L2 0 20'))
        self.assertEqual((res.tiempo_total, estaciones(res.ruta_p)), (8, [1, 4, 3]))

    def test_b_sin_choques_coincide_con_las_minimas(self):
        p = grafo([1] * 6, '1 2 5 L1, 2 3 5 L1, 4 5 2 L2, 5 6 2 L2', '1 4 3 6')
        res = self.resolver_con_exito(p)
        self.assertEqual(res.ruta_p.pasos, em.camino_minimo(p, 1, 3, 0).pasos)
        self.assertEqual(res.ruta_a.pasos, em.camino_minimo(p, 4, 6, 6).pasos)

    def test_retraso_cambia_el_desfase(self):
        base = ([1] * 4, '1 2 5 L1, 3 4 4 L2', '1 3 2 4')
        self.assertEqual(self.resolver_con_exito(grafo(*base)).ruta_a.salida, 1)
        res = self.resolver_con_exito(grafo(*base, extra='RETRASO L2'))
        self.assertEqual((res.tiempo_total, res.ruta_p.salida, res.ruta_a.salida), (8, 3, 0))

    def test_cierre_hace_esperar_si_no_hay_alternativa(self):
        p = grafo([1] * 5, '1 2 4 L1, 2 3 8 L4, 4 5 3 L9', '1 4 3 5', 'CIERRE L4 0 10')
        res = self.resolver_con_exito(p)
        self.assertEqual(res.tiempo_total, 10 + 1 + 8)
        self.assertIn(em.EV_ESPERA, [x.evento for x in res.ruta_p.pasos])

    def test_mismo_origen_con_distinta_duracion(self):
        p = grafo([1] * 3, '1 2 9 L1, 1 3 4 L2', '1 1 2 3')
        res = self.resolver_con_exito(p)
        self.assertEqual((res.ruta_p.salida, res.ruta_a.salida), (0, 5))

    def test_mismo_origen_con_igual_duracion_falla(self):
        # llegar juntos obliga a salir juntos de la misma estación
        self.assertSinPlan(grafo([1] * 3, '1 2 5 L1, 1 3 5 L2', '1 1 2 3'))

    def test_mismo_destino_falla(self):
        # D1 y D2 deben ser estaciones distintas (sección 4 del encargo)
        self.assertSinPlan(grafo([1] * 3, '1 3 5 L1, 2 3 5 L2', '1 2 3 3'))

    def test_origen_igual_a_destino(self):
        p = grafo([1] * 3, '2 3 5 L1', '1 2 1 3')
        res = self.resolver_con_exito(p)
        self.assertEqual((res.ruta_p.salida, res.ruta_a.salida), (5, 0))

    def test_desempate_menor_suma_de_salidas(self):
        # Amélie puede ir directo (sale en 6) o por la 5 (sale en 2): regla del encargo
        p = grafo([1] * 5, '1 2 10 L1, 3 4 4 L2, 3 5 4 L2, 5 4 4 L2', '1 3 2 4')
        self.assertEqual(self.resolver_con_exito(p).ruta_a.salida, 2)


class PruebasAuxiliares(unittest.TestCase):
    def test_enumerar_no_repite_estaciones(self):
        p = grafo([1] * 4, '1 2 1 L1, 2 1 1 L1, 2 3 1 L1, 3 2 1 L1, 1 3 1 L2, 3 4 1 L1', '1 1 4 4')
        caminos = [[t.destino for t in c] for c in em.enumerar_caminos(p, 1, 4)]
        self.assertEqual(caminos, [[2, 3, 4], [3, 4]])

    def test_enumerar_distingue_lineas_paralelas(self):
        p = grafo([1] * 2, '1 2 5 L1, 1 2 7 L2', '1 1 2 2')
        self.assertEqual([c[0].linea for c in em.enumerar_caminos(p, 1, 2)], ['L1', 'L2'])

    def test_enumerar_respeta_el_tope(self):
        p = grafo([1] * 2, '1 2 5 L1, 1 2 7 L2', '1 1 2 2')
        self.assertEqual([c[0].linea for c in em.enumerar_caminos(p, 1, 2, 6)], ['L1'])

    def test_el_tope_se_incluye(self):
        # llegar exactamente en el tope cuenta, tanto al enumerar como al simular
        p = grafo([1] * 2, '1 2 5 L1, 1 2 7 L2', '1 1 2 2')
        self.assertEqual(len(em.enumerar_caminos(p, 1, 2, 7)), 2)
        self.assertEqual(sorted(em.candidatos_por_llegada(p, 1, 2, 7)), [5, 6, 7])

    def test_empate_total_gana_el_primero_enumerado(self):
        p = grafo([1] * 6, '1 2 2 L1, 2 4 2 L1, 1 3 2 L2, 3 4 2 L2, 5 6 4 L9', '1 5 4 6')
        ruta_p, _ = em.buscar_plan(p, 20)
        self.assertEqual(estaciones(ruta_p), [1, 2, 4])

    def test_horizonte(self):
        p = grafo([1, 2, 3], '1 2 4 L1, 2 3 8 L2', '1 1 3 3',
                  'RETRASO L2\nCIERRE L1 3 9\nCIERRE L7')
        self.assertEqual(em.calcular_horizonte(p, 100), 100 + (4 + 16) + (1 + 2 + 3) + 9)

    def test_simular_da_la_misma_llegada_que_camino_minimo(self):
        random.seed(11)
        comparados = 0
        for _ in range(300):
            p = problema_aleatorio()
            t0 = random.randint(0, 12)
            ruta = em.camino_minimo(p, p.origen_p, p.destino_p, t0)
            if ruta is None:
                continue
            tuneles = []
            for x in ruta.pasos:
                if x.evento == em.EV_VIAJE:
                    tuneles.append(min(
                        (t for t in p.ady[x.desde]
                         if t.destino == x.estacion and t.linea == x.linea),
                        key=p.tiempo_tunel))
            simulada = em.simular_camino(p, p.origen_p, tuneles, t0)
            self.assertEqual(simulada.pasos, ruta.pasos)
            comparados += 1
        self.assertGreater(comparados, 100)


# ----------------------------------------------------------------------
# Referencia independiente: no usa ninguna función de la sección 6.
# ----------------------------------------------------------------------

def problema_aleatorio():
    n = random.randint(3, 5)
    lineas = ['L1', 'L2', 'L3']
    tuneles = ', '.join('%d %d %d %s' % (random.randint(1, n), random.randint(1, n),
                                         random.randint(0, 4), random.choice(lineas))
                        for _ in range(random.randint(2, 10)))
    extra = []
    for _ in range(random.randint(0, 2)):
        a = random.randint(0, 8)
        extra.append('CIERRE %s %d %d' % (random.choice(lineas), a, a + random.randint(1, 6)))
    if random.random() < 0.15:
        extra.append('CIERRE %s' % random.choice(lineas))
    if random.random() < 0.3:
        extra.append('RETRASO %s' % random.choice(lineas))
    mision = ' '.join(str(random.randint(1, n)) for _ in range(4))
    return grafo([random.randint(0, 3) for _ in range(n)], tuneles, mision, '\n'.join(extra))


def ref_transbordo_cerrado(p, a, b, t):
    return any(c.linea in (a, b) and c.inicio <= t < c.fin for c in p.cierres)


def ref_viajes(p, origen, tuneles, salida):
    """[(desde, sale, hasta, llega, linea)], avanzando minuto a minuto."""
    t, linea, viajes = salida, None, []
    for tun in tuneles:
        if linea is not None and linea != tun.linea:
            limite = t + 200                    # pasado esto, es un cierre sin fin
            while ref_transbordo_cerrado(p, linea, tun.linea, t):
                t += 1
                if t > limite:
                    return None
            t += p.transbordo[tun.origen]
        llega = t + tun.tiempo * p.retrasos.get(tun.linea, 1)
        viajes.append((tun.origen, t, tun.destino, llega, tun.linea))
        t, linea = llega, tun.linea
    return viajes


def ref_caminos(p, origen, destino):
    """Por niveles (no en profundidad): alarga todos los caminos de a un túnel."""
    completos, nivel = [], [(origen, [origen], [])]
    while nivel:
        siguiente = []
        for u, vistas, tuneles in nivel:
            if u == destino:
                completos.append(tuneles)
                continue
            for t in p.ady[u]:
                if t.destino not in vistas:
                    siguiente.append((t.destino, vistas + [t.destino], tuneles + [t]))
        nivel = siguiente
    return completos


def ref_presencia(origen, salida, viajes):
    """Conjunto de (estación, minuto) en que la persona está presente."""
    presente, estacion, desde = set(), origen, salida
    for (_, sale, hasta, llega, _) in viajes:
        presente.update((estacion, m) for m in range(desde, sale + 1))
        estacion, desde = hasta, llega
    presente.add((estacion, desde))
    return presente


def ref_choca_en_tunel(viajes_p, viajes_a):
    for (u1, s1, v1, l1, linea1) in viajes_p:
        for (u2, s2, v2, l2, linea2) in viajes_a:
            if linea1 != linea2:
                continue
            if (u1, v1) == (u2, v2) and s1 == s2:
                return True
            if (u1, v1) == (v2, u2) and max(s1, s2) < min(l1, l2):
                return True
    return False


def ref_opciones(p, origen, destino, limite):
    """{llegada: [(salida, viajes)]}"""
    opciones = {}
    for tuneles in ref_caminos(p, origen, destino):
        for salida in range(limite + 1):
            viajes = ref_viajes(p, origen, tuneles, salida)
            if viajes is not None:
                llega = viajes[-1][3] if viajes else salida
                if llega <= limite:
                    opciones.setdefault(llega, []).append((salida, viajes))
    return opciones


def ref_mejor_plan(p, limite):
    """(T_max, suma de salidas) del mejor plan con llegada <= limite, o None."""
    de_p = ref_opciones(p, p.origen_p, p.destino_p, limite)
    de_a = ref_opciones(p, p.origen_a, p.destino_a, limite)
    for t in range(limite + 1):
        sumas = []
        for sp, vp in de_p.get(t, []):
            for sa, va in de_a.get(t, []):
                juntos = ref_presencia(p.origen_p, sp, vp) & ref_presencia(p.origen_a, sa, va)
                if not juntos and not ref_choca_en_tunel(vp, va):
                    sumas.append(sp + sa)
        if sumas:
            return t, min(sumas)
    return None


class PruebasAleatorias(Base):
    def test_resolver_vs_referencia(self):
        """El plan es el óptimo (ningún T menor sirve) y los FALLO son reales:
        la referencia busca incluso 10 minutos más allá del horizonte."""
        random.seed(2627)
        exitos = fallos = con_rodeo = 0
        for _ in range(400):
            p = problema_aleatorio()
            minimas = (em.camino_minimo(p, p.origen_p, p.destino_p),
                       em.camino_minimo(p, p.origen_a, p.destino_a))
            if None in minimas:
                self.assertIsNone(em.resolver(p)[0])
                continue
            t0 = max(r.llegada for r in minimas)
            limite = em.calcular_horizonte(p, t0) + 10
            esperado = ref_mejor_plan(p, limite)
            if esperado is None:
                self.assertSinPlan(p)
                fallos += 1
            else:
                res = self.resolver_con_exito(p)
                self.assertEqual((res.tiempo_total, res.ruta_p.salida + res.ruta_a.salida),
                                 esperado)
                exitos += 1
                con_rodeo += res.tiempo_total > t0
        # que la muestra cubra de verdad los tres tipos de caso
        self.assertGreater(exitos, 30)
        self.assertGreater(fallos, 30)
        self.assertGreater(con_rodeo, 3)

    def test_agrandar_el_tope_no_cambia_el_resultado(self):
        random.seed(5)
        for _ in range(200):
            p = problema_aleatorio()
            minimas = (em.camino_minimo(p, p.origen_p, p.destino_p),
                       em.camino_minimo(p, p.origen_a, p.destino_a))
            if None in minimas:
                continue
            h = em.calcular_horizonte(p, max(r.llegada for r in minimas))
            de_una_vez = em.buscar_plan(p, h)
            res, _ = em.resolver(p)
            if de_una_vez is None:
                self.assertIsNone(res)
            else:
                self.assertEqual((res.ruta_p.pasos, res.ruta_a.pasos),
                                 (de_una_vez[0].pasos, de_una_vez[1].pasos))


if __name__ == '__main__':
    unittest.main(verbosity=1)
